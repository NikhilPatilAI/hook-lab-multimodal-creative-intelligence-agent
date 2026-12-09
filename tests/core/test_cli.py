from __future__ import annotations

from typer.testing import CliRunner

from hooklab_core import __version__
from hooklab_core.cli import app

runner = CliRunner()


def test_version_command_prints_package_version() -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert result.stdout.strip() == __version__


def test_no_arguments_shows_help() -> None:
    result = runner.invoke(app, [])
    assert "Usage" in result.output


def test_schema_command_prints_the_timeline_json_schema() -> None:
    import json

    result = runner.invoke(app, ["schema"])
    assert result.exit_code == 0
    schema = json.loads(result.stdout)
    assert schema["title"] == "Hook Lab timeline"
    assert "windows" in schema["properties"]


def test_committed_schema_matches_the_code() -> None:
    from pathlib import Path

    committed = Path(__file__).resolve().parents[2] / "docs" / "schemas" / "timeline.schema.json"
    result = runner.invoke(app, ["schema"])
    assert result.exit_code == 0
    assert committed.read_text(encoding="utf-8") == result.stdout, (
        "docs/schemas/timeline.schema.json is stale: run uv run hooklab schema --write"
    )


def test_schema_write_creates_the_file(tmp_path) -> None:  # type: ignore[no-untyped-def]
    target = tmp_path / "s" / "timeline.schema.json"
    result = runner.invoke(app, ["schema", "--write", "--path", str(target)])
    assert result.exit_code == 0
    assert target.read_text(encoding="utf-8").endswith("}\n")


def test_perceive_rejects_a_fake_video_with_a_clear_message(tmp_path) -> None:  # type: ignore[no-untyped-def]
    fake = tmp_path / "clip.mp4"
    fake.write_bytes(b"definitely not a video file")
    result = runner.invoke(app, ["perceive", str(fake)])
    assert result.exit_code == 2
    assert "bad_magic" in result.output
