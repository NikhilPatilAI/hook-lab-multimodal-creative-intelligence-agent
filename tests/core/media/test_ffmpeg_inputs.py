"""FFmpeg and ffprobe may read only local files, and the raw upload only with its own demuxer."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

import hooklab_core
from hooklab_core.media.ffmpeg import (
    PROTOCOL_WHITELIST,
    MediaToolError,
    demuxer_for,
    input_args,
    run_tool,
)
from hooklab_core.media.probe import probe
from hooklab_core.media.validate import UploadRejected, validate_upload

PACKAGE = Path(hooklab_core.__file__).parent


def test_input_args_whitelist_protocols_before_the_input() -> None:
    args = input_args(Path("clip.mp4"))
    assert args[:2] == ["-protocol_whitelist", PROTOCOL_WHITELIST]
    assert args[-2:] == ["-i", "clip.mp4"]
    assert "-f" not in args


def test_input_args_force_the_sniffed_demuxer() -> None:
    args = input_args(Path("clip.webm"), family="matroska")
    assert args[args.index("-f") + 1] == "matroska"
    assert args.index("-f") < args.index("-i")


@pytest.mark.parametrize(("family", "demuxer"), [("isobmff", "mov"), ("matroska", "matroska")])
def test_each_container_family_has_one_demuxer(family: str, demuxer: str) -> None:
    assert demuxer_for(family) == demuxer


def test_unknown_family_is_refused() -> None:
    with pytest.raises(ValueError, match="container family"):
        demuxer_for("hls")


def test_a_playlist_pointing_at_the_network_is_never_fetched(tmp_path: Path) -> None:
    playlist = tmp_path / "evil.m3u8"
    playlist.write_text(
        "#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXTINF:1,\nhttp://127.0.0.1:9/segment.ts\n"
        "#EXT-X-ENDLIST\n",
        encoding="utf-8",
    )
    # FFmpeg's own HLS default would allow 'file,crypto,data'; the message names ours.
    with pytest.raises(MediaToolError, match="not on whitelist 'file,pipe'"):
        probe(playlist, timeout_s=20)


def test_a_playlist_named_mp4_is_read_as_mp4_and_fails(tmp_path: Path) -> None:
    disguised = tmp_path / "evil.mp4"
    disguised.write_text("#EXTM3U\n#EXTINF:1,\nfile.ts\n#EXT-X-ENDLIST\n", encoding="utf-8")
    with pytest.raises(MediaToolError):
        probe(disguised, family="isobmff", timeout_s=20)
    with pytest.raises(UploadRejected):
        validate_upload(disguised)


def test_ffmpeg_runs_with_the_allocation_cap() -> None:
    out = run_tool(
        "ffmpeg", ["-f", "lavfi", "-i", "testsrc=d=0.1", "-f", "null", "-"], timeout_s=30
    )
    assert out == b""


@pytest.mark.skipif(sys.platform == "win32", reason="rlimits exist only on POSIX")
def test_posix_children_get_memory_and_file_size_limits() -> None:
    from hooklab_core.media.ffmpeg import _posix_limits

    assert _posix_limits() is not None


def test_no_code_reading_media_builds_its_own_input_flag() -> None:
    """Every ``-i`` outside the runner goes through ``input_args``. Synthetic fixtures are exempt:
    they read only FFmpeg's built-in sources and files this code just wrote."""
    offenders = []
    for path in PACKAGE.rglob("*.py"):
        rel = path.relative_to(PACKAGE).as_posix()
        if rel == "media/ffmpeg.py" or rel.startswith("synth/"):
            continue
        if re.search(r'"-i"', path.read_text(encoding="utf-8")):
            offenders.append(rel)
    assert offenders == []
