"""Export holds the user's data and no secrets; deletion removes the user, their own workspaces,
files no one else references and derived data, and leaves shared workspaces and files alone."""

from __future__ import annotations

import io
import json
import uuid
import zipfile
from pathlib import Path

import pytest
from sqlalchemy import Engine, func, insert, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from hooklab_core import account
from hooklab_core.auth import hash_password, new_api_key
from hooklab_core.db import repo
from hooklab_core.db.tables import (
    memberships,
    rate_limits,
    stage_results,
    users,
    videos,
    workspaces,
)
from hooklab_core.ratelimit import Limit, hit
from hooklab_core.storage import LocalStorage, StorageError, video_key

pytestmark = pytest.mark.integration

EMAIL = "creator@example.com"


def _video(engine: Engine, storage: LocalStorage, ws: uuid.UUID, tmp: Path, seed: str) -> str:
    sha = uuid.uuid5(uuid.NAMESPACE_DNS, seed).hex * 2
    key = video_key(sha, ".mp4")
    src = tmp / f"{seed}.mp4"
    src.write_bytes(b"not really a video")
    storage.put_file(key, src)
    repo.upsert_video(
        engine,
        ws,
        sha256=sha,
        filename=f"{seed}.mp4",
        size_bytes=18,
        duration_s=3.0,
        storage_key=key,
    )
    with engine.begin() as conn:
        conn.execute(
            pg_insert(stage_results)
            .values(video_sha256=sha, stage="probe", version="1", payload={})
            .on_conflict_do_nothing()
        )
    return key


def _count(engine: Engine, table: object, where: object) -> int:
    with engine.connect() as conn:
        return int(conn.execute(select(func.count()).select_from(table).where(where)).scalar_one())  # type: ignore[arg-type]


@pytest.fixture
def storage(tmp_path: Path) -> LocalStorage:
    return LocalStorage(tmp_path / "storage")


def test_export_holds_the_data_and_no_secrets(
    pg_engine: Engine, storage: LocalStorage, tmp_path: Path
) -> None:
    me = repo.create_account(
        pg_engine, email=EMAIL, password_hash=hash_password("a long passphrase"), workspace_name="S"
    )
    _video(pg_engine, storage, me.workspace_id, tmp_path, "mine")
    key, digest = new_api_key()
    repo.create_api_key(pg_engine, me, "laptop", digest, key[:12])
    blob = account.export_zip(pg_engine, me.user_id)
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        names = set(zf.namelist())
        manifest = json.loads(zf.read("manifest.json"))
        account_rows = json.loads(zf.read("account.json"))
        keys = json.loads(zf.read("api_keys.json"))
        vids = json.loads(zf.read("videos.json"))
        everything = b"".join(zf.read(n) for n in names).decode("utf-8")
    assert {
        "manifest.json",
        "account.json",
        "reports.json",
        "creator_voices.json",
        "caption_terms.json",
    } <= names
    assert account_rows[0]["email"] == EMAIL
    assert "password_hash" not in account_rows[0]
    assert keys[0]["name"] == "laptop"
    assert "key_hash" not in keys[0]
    assert vids[0]["filename"] == "mine.mp4"
    assert manifest["videos"][0]["download"] == f"/v1/videos/{vids[0]['id']}/file"
    assert "argon2" not in everything
    assert digest not in everything
    assert key not in everything


def test_delete_removes_what_only_this_user_owns(
    pg_engine: Engine, storage: LocalStorage, tmp_path: Path
) -> None:
    me = repo.create_account(
        pg_engine, email=EMAIL, password_hash=hash_password("a long passphrase"), workspace_name="S"
    )
    friend = repo.create_account(
        pg_engine,
        email="friend@example.com",
        password_hash="x",  # noqa: S106
        workspace_name="F",
    )
    # A team workspace the user shares with a friend survives.
    with pg_engine.begin() as conn:
        team = conn.execute(
            insert(workspaces).values(name="Team").returning(workspaces.c.id)
        ).scalar_one()
        conn.execute(
            insert(memberships).values(workspace_id=team, user_id=me.user_id, role="owner")
        )
        conn.execute(
            insert(memberships).values(workspace_id=team, user_id=friend.user_id, role="member")
        )
    mine = _video(pg_engine, storage, me.workspace_id, tmp_path, "mine")
    both = _video(pg_engine, storage, me.workspace_id, tmp_path, "both")
    _video(pg_engine, storage, friend.workspace_id, tmp_path, "both")  # same file, friend's copy
    in_team = _video(pg_engine, storage, team, tmp_path, "team")
    hit(pg_engine, Limit("login_email", 10, 900), EMAIL)

    done = account.delete_account(pg_engine, storage, me.user_id, EMAIL)

    assert done.workspaces == 1
    assert done.kept_shared_workspaces == 1
    assert done.videos == 2
    assert _count(pg_engine, users, users.c.id == me.user_id) == 0
    assert _count(pg_engine, workspaces, workspaces.c.id == me.workspace_id) == 0
    assert _count(pg_engine, workspaces, workspaces.c.id == team) == 1
    assert not storage.exists(mine)
    assert storage.exists(both)  # the friend still has it
    assert storage.exists(in_team)
    assert _count(pg_engine, videos, videos.c.storage_key == both) == 1
    assert _count(pg_engine, stage_results, stage_results.c.video_sha256 == mine[10:74]) == 0
    assert _count(pg_engine, stage_results, stage_results.c.video_sha256 == both[10:74]) == 1
    assert _count(pg_engine, rate_limits, rate_limits.c.bucket == "login_email") == 0
    assert repo.find_login(pg_engine, EMAIL) is None


def test_prefix_delete_removes_a_folder_and_never_the_root(
    storage: LocalStorage, tmp_path: Path
) -> None:
    src = tmp_path / "f.mp4"
    src.write_bytes(b"x")
    storage.put_file("surgeon/run1/a.mp4", src)
    storage.put_file("surgeon/run1/b.mp4", src)
    storage.put_file("surgeon/run2/a.mp4", src)
    storage.delete_prefix("surgeon/run1")
    assert not storage.exists("surgeon/run1/a.mp4")
    assert storage.exists("surgeon/run2/a.mp4")
    storage.delete_prefix("surgeon/missing")  # nothing there: no error
    with pytest.raises(StorageError):
        storage.delete_prefix("")
