"""Upload hardening: extension, magic bytes, size and probe caps (spec section on security)."""

from __future__ import annotations

from pathlib import Path

import pytest

from hooklab_core.media.probe import ProbeInfo
from hooklab_core.media.validate import (
    ALLOWED_EXTENSIONS,
    MediaLimits,
    UploadRejected,
    check_probe,
    check_upload_file,
    sniff_container,
)

MP4_HEAD = b"\x00\x00\x00\x20ftypisom\x00\x00\x02\x00isomiso2avc1mp41"
MKV_HEAD = b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81\x01"


def _file(tmp_path: Path, name: str, data: bytes) -> Path:
    path = tmp_path / name
    path.write_bytes(data)
    return path


def _probe(**overrides: object) -> ProbeInfo:
    base: dict[str, object] = {
        "duration_s": 12.0,
        "width": 1080,
        "height": 1920,
        "fps": 30.0,
        "has_video": True,
        "has_audio": True,
        "video_codec": "h264",
        "audio_codec": "aac",
        "rotation": 0,
        "format_name": "mov,mp4,m4a,3gp,3g2,mj2",
    }
    base.update(overrides)
    return ProbeInfo.model_validate(base)


def test_spec_caps() -> None:
    limits = MediaLimits()
    assert limits.max_bytes == 200 * 1024 * 1024
    assert limits.max_duration_s == 180.0
    assert {".mp4", ".mov", ".webm"} <= ALLOWED_EXTENSIONS


def test_sniffs_iso_bmff_and_matroska() -> None:
    assert sniff_container(MP4_HEAD) == "isobmff"
    assert sniff_container(MKV_HEAD) == "matroska"


@pytest.mark.parametrize(
    "head", [b"", b"\x89PNG\r\n\x1a\n" + b"\0" * 8, b"MZ\x90\x00" + b"\0" * 12, b"%PDF-1.7\n"]
)
def test_other_files_are_not_video(head: bytes) -> None:
    assert sniff_container(head) is None


def test_accepts_an_mp4(tmp_path: Path) -> None:
    assert check_upload_file(_file(tmp_path, "clip.mp4", MP4_HEAD + bytes(64))) == "isobmff"


def test_extension_is_case_insensitive(tmp_path: Path) -> None:
    assert check_upload_file(_file(tmp_path, "CLIP.MOV", MP4_HEAD + bytes(64))) == "isobmff"


@pytest.mark.parametrize(
    ("name", "data", "code"),
    [
        ("clip.exe", MP4_HEAD, "bad_extension"),
        ("clip.mp4.exe", MP4_HEAD, "bad_extension"),
        ("clip.mp4", b"\x89PNG\r\n\x1a\n" + bytes(32), "bad_magic"),
        ("clip.mp4", MKV_HEAD + bytes(32), "container_mismatch"),
        ("clip.mp4", b"", "empty"),
    ],
)
def test_rejections(tmp_path: Path, name: str, data: bytes, code: str) -> None:
    with pytest.raises(UploadRejected) as err:
        check_upload_file(_file(tmp_path, name, data))
    assert err.value.code == code


def test_rejects_oversized_files(tmp_path: Path) -> None:
    path = _file(tmp_path, "clip.mp4", MP4_HEAD + bytes(64))
    with pytest.raises(UploadRejected) as err:
        check_upload_file(path, MediaLimits(max_bytes=50))
    assert err.value.code == "too_large"


def test_rejects_missing_files(tmp_path: Path) -> None:
    with pytest.raises(UploadRejected) as err:
        check_upload_file(tmp_path / "nope.mp4")
    assert err.value.code == "not_found"


def test_probe_within_caps_passes() -> None:
    check_probe(_probe())


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"has_video": False, "width": 0, "height": 0}, "no_video_stream"),
        ({"duration_s": 181.0}, "too_long"),
        ({"duration_s": 0.2}, "too_short"),
        ({"width": 4320, "height": 7680}, "resolution_too_high"),
    ],
)
def test_probe_rejections(overrides: dict[str, object], code: str) -> None:
    with pytest.raises(UploadRejected) as err:
        check_probe(_probe(**overrides))
    assert err.value.code == code
    assert str(err.value)
