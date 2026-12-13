"""Data export and account deletion, in the spirit of India's DPDP Act 2023.

Export: one ZIP of JSON files with everything Hook Lab holds about the user and their
workspaces. Videos are not inside (they can be hundreds of MB); the manifest lists each one
with its download path. Secrets never leave: no password hash, no token or key hashes, no share
tokens (only their hashes exist, and those are left out too).

Deletion: the user, every workspace where they are the only member (rows cascade), the stored
files no remaining workspace references, the cached perception results of those videos, and the
rate-limit counters keyed by their email. No log of the deletion keeps personal data.
"""

from __future__ import annotations

import io
import json
import logging
import uuid
import zipfile
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Final

from sqlalchemy import Connection, Engine, Table, delete, func, select

from hooklab_core.db.tables import (
    agent_threads,
    api_keys,
    arena_polls,
    arena_votes,
    billing_orders,
    caption_terms,
    creator_voices,
    jobs,
    ledger_entries,
    ledger_handles,
    llm_calls,
    memberships,
    rate_limits,
    reports,
    script_runs,
    share_links,
    stage_results,
    surgeon_runs,
    tool_audit,
    users,
    videos,
    voice_lines,
    voice_tests,
    workspaces,
    youtube_connections,
)
from hooklab_core.ratelimit import key_digest
from hooklab_core.storage import Storage, StorageError

log = logging.getLogger(__name__)

EXPORT_VERSION: Final = "1"
# Columns that are secrets or hashes of secrets: never exported.
_SECRET_COLUMNS: Final = frozenset(
    {
        "password_hash",
        "key_hash",
        "token_hash",
        "refresh_token_sealed",
        "access_token_sealed",
        "verifier_sealed",
        "voter_hash",
    }
)
# Per-workspace tables in the export, with the file name each lands in.
_WORKSPACE_TABLES: Final[tuple[tuple[str, Table], ...]] = (
    ("videos.json", videos),
    ("jobs.json", jobs),
    ("reports.json", reports),
    ("surgeon_runs.json", surgeon_runs),
    ("script_runs.json", script_runs),
    ("creator_voices.json", creator_voices),
    ("caption_terms.json", caption_terms),
    ("voice_lines.json", voice_lines),
    ("voice_tests.json", voice_tests),
    ("agent_threads.json", agent_threads),
    ("api_keys.json", api_keys),
    ("share_links.json", share_links),
    ("youtube_connections.json", youtube_connections),
    ("ledger_handles.json", ledger_handles),
    ("ledger_entries.json", ledger_entries),
    ("arena_polls.json", arena_polls),
    ("billing_orders.json", billing_orders),
    ("llm_calls.json", llm_calls),
    ("tool_audit.json", tool_audit),
)


def _jsonable(value: Any) -> Any:
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list) and value and isinstance(value[0], float) and len(value) > 64:
        return None  # embeddings: model output, not the creator's data, and large
    return value


def _rows(conn: Connection, table: Table, where: Any) -> list[dict[str, Any]]:
    cols = [c for c in table.c if c.name not in _SECRET_COLUMNS and c.name != "embedding"]
    result = conn.execute(select(*cols).where(where))
    return [{k: _jsonable(v) for k, v in row._mapping.items()} for row in result]


def _workspace_ids(conn: Connection, user_id: uuid.UUID) -> list[uuid.UUID]:
    return list(
        conn.execute(select(memberships.c.workspace_id).where(memberships.c.user_id == user_id))
        .scalars()
        .all()
    )


def export_zip(engine: Engine, user_id: uuid.UUID) -> bytes:
    """Everything held about the user, as a ZIP of JSON files."""
    files: dict[str, Any] = {}
    with engine.connect() as conn:
        files["account.json"] = _rows(conn, users, users.c.id == user_id)
        ids = _workspace_ids(conn, user_id)
        files["workspaces.json"] = _rows(conn, workspaces, workspaces.c.id.in_(ids))
        files["memberships.json"] = _rows(conn, memberships, memberships.c.workspace_id.in_(ids))
        for name, table in _WORKSPACE_TABLES:
            files[name] = _rows(conn, table, table.c.workspace_id.in_(ids))
        polls = select(arena_polls.c.id).where(arena_polls.c.workspace_id.in_(ids))
        files["arena_votes.json"] = _rows(conn, arena_votes, arena_votes.c.poll_id.in_(polls))
    manifest = {
        "export_version": EXPORT_VERSION,
        "exported_at": datetime.now(UTC).isoformat(),
        "files": sorted(files),
        "videos": [
            {"id": v["id"], "filename": v["filename"], "download": f"/v1/videos/{v['id']}/file"}
            for v in files["videos.json"]
        ],
        "not_included": [
            "Video files (download each from the path listed above).",
            "Password, session and API key hashes, share and poll link tokens, and sealed"
            " YouTube tokens: secrets stay secret.",
            "Arena voters' ids: votes are listed without who cast them.",
            "Embeddings: numbers computed by Hook Lab's models, not your data.",
        ],
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
        for name, rows in files.items():
            zf.writestr(name, json.dumps(rows, indent=2, ensure_ascii=False, default=str))
    return buf.getvalue()


@dataclass(frozen=True, slots=True)
class Deleted:
    workspaces: int
    videos: int
    files: int
    kept_shared_workspaces: int


def _sole_workspaces(conn: Connection, user_id: uuid.UUID) -> tuple[list[uuid.UUID], int]:
    ids = _workspace_ids(conn, user_id)
    if not ids:
        return [], 0
    counts: dict[uuid.UUID, int] = dict(
        conn.execute(
            select(memberships.c.workspace_id, func.count())
            .where(memberships.c.workspace_id.in_(ids))
            .group_by(memberships.c.workspace_id)
        ).all()
    )
    sole = [ws for ws in ids if counts.get(ws, 0) == 1]
    return sole, len(ids) - len(sole)


def _unreferenced(conn: Connection, column: Any, values: Iterable[str]) -> list[str]:
    values = sorted(set(values))
    if not values:
        return []
    still = set(conn.execute(select(column).where(column.in_(values))).scalars().all())
    return [v for v in values if v not in still]


def delete_account(engine: Engine, storage: Storage, user_id: uuid.UUID, email: str) -> Deleted:
    """Delete the user and what only they own. Files go after the rows commit, so a crash leaves
    orphan files (never rows that point at missing files)."""
    with engine.begin() as conn:
        sole, shared = _sole_workspaces(conn, user_id)
        vids: list[Mapping[str, Any]] = [
            dict(r._mapping)
            for r in conn.execute(
                select(videos.c.storage_key, videos.c.sha256).where(videos.c.workspace_id.in_(sole))
            )
        ]
        runs = list(
            conn.execute(select(surgeon_runs.c.id).where(surgeon_runs.c.workspace_id.in_(sole)))
            .scalars()
            .all()
        )
        if sole:
            conn.execute(delete(workspaces).where(workspaces.c.id.in_(sole)))
        conn.execute(delete(users).where(users.c.id == user_id))
        conn.execute(delete(rate_limits).where(rate_limits.c.key == key_digest(email)))
        keys = _unreferenced(conn, videos.c.storage_key, (v["storage_key"] for v in vids))
        shas = _unreferenced(conn, videos.c.sha256, (v["sha256"] for v in vids))
        if shas:
            conn.execute(delete(stage_results).where(stage_results.c.video_sha256.in_(shas)))
    removed = 0
    for key in keys:
        try:
            storage.delete(key)
            removed += 1
        except StorageError:
            log.warning("could not delete a stored upload during account deletion")
    for run_id in runs:
        try:
            storage.delete_prefix(f"surgeon/{run_id}")
        except StorageError:
            log.warning("could not delete a Hook Surgeon folder during account deletion")
    log.info("account deleted: %d workspace(s), %d file(s)", len(sole), removed)
    return Deleted(
        workspaces=len(sole), videos=len(vids), files=removed, kept_shared_workspaces=shared
    )
