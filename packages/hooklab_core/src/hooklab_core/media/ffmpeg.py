"""Safe FFmpeg and ffprobe execution.

Rules (AGENTS.md, FFmpeg safety): argument lists only, never ``shell=True``; every call has a
timeout; stdin is closed; a stuck process is killed. Callers own their temporary directories and
clean them up.

Inputs (M11): every file is opened through ``input_args``, which allows only the ``file`` and
``pipe`` protocols, and the raw upload is opened with the demuxer of its sniffed container, so a
crafted file cannot be read as a playlist that fetches URLs or other files. FFmpeg gets a
per-allocation cap, and on POSIX each child gets address-space and file-size limits.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import threading
from collections.abc import Callable, Iterator, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Final, Literal

import numpy as np
from numpy.typing import NDArray

Tool = Literal["ffmpeg", "ffprobe"]
QUIET: Final = ("-nostdin", "-hide_banner", "-loglevel", "error")
PROTOCOL_WHITELIST: Final = "file,pipe"
# Largest single heap block FFmpeg may allocate; a 4K RGB frame is about 25 MB.
MAX_ALLOC_BYTES: Final = 512 * 1024 * 1024
# POSIX child limits: address space and the largest file a child may write.
CHILD_ADDRESS_SPACE_BYTES: Final = 4 * 1024 * 1024 * 1024
CHILD_FILE_SIZE_BYTES: Final = 2 * 1024 * 1024 * 1024
_DEMUXERS: Final = {"isobmff": "mov", "matroska": "matroska"}


class MediaToolError(RuntimeError):
    """FFmpeg or ffprobe failed."""


class MediaToolMissing(MediaToolError):
    """FFmpeg or ffprobe is not installed."""


class MediaToolTimeout(MediaToolError):
    """FFmpeg or ffprobe ran past its timeout and was killed."""


@lru_cache(maxsize=2)
def tool_path(name: Tool) -> str:
    """Absolute path of ``ffmpeg`` or ``ffprobe`` on PATH."""
    found = shutil.which(name)
    if not found:
        raise MediaToolMissing(f"{name} was not found on PATH; install FFmpeg 6.1 or newer")
    return found


def demuxer_for(family: str) -> str:
    """The one FFmpeg demuxer allowed for a sniffed container family."""
    try:
        return _DEMUXERS[family]
    except KeyError:
        raise ValueError(f"unknown container family {family!r}") from None


def input_args(path: Path, *, family: str | None = None) -> list[str]:
    """``-i path`` with the protocol whitelist, and the demuxer forced when ``family`` is known.
    Use the family for the raw upload; files this code wrote itself may leave it out."""
    args = ["-protocol_whitelist", PROTOCOL_WHITELIST]
    if family is not None:
        args += ["-f", demuxer_for(family)]
    return [*args, "-i", str(path)]


def _posix_limits() -> Callable[[], None] | None:
    """A ``preexec_fn`` that caps the child's memory and output size, or None off POSIX."""
    # Both branches sit under the platform check, so mypy finds no unreachable code on either OS.
    if sys.platform == "win32":
        return None
    else:
        import resource  # POSIX only

        def apply() -> None:
            resource.setrlimit(
                resource.RLIMIT_AS, (CHILD_ADDRESS_SPACE_BYTES, CHILD_ADDRESS_SPACE_BYTES)
            )
            resource.setrlimit(
                resource.RLIMIT_FSIZE, (CHILD_FILE_SIZE_BYTES, CHILD_FILE_SIZE_BYTES)
            )

        return apply


def _command(name: Tool, args: Sequence[str]) -> list[str]:
    caps = ["-max_alloc", str(MAX_ALLOC_BYTES)] if name == "ffmpeg" else []
    return [tool_path(name), *caps, *args]


def _tail(stderr: bytes, limit: int = 600) -> str:
    return stderr.decode("utf-8", errors="replace").strip()[-limit:]


def run_tool(
    name: Tool,
    args: Sequence[str],
    *,
    timeout_s: float,
    cwd: Path | None = None,
    input_bytes: bytes | None = None,
) -> bytes:
    """Run a tool to completion and return its stdout; raise on a non-zero exit or timeout."""
    cmd = _command(name, args)
    try:
        if input_bytes is None:
            proc = subprocess.run(
                cmd,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=timeout_s,
                check=False,
                cwd=cwd,
                preexec_fn=_posix_limits(),
            )
        else:
            proc = subprocess.run(
                cmd,
                input=input_bytes,
                capture_output=True,
                timeout=timeout_s,
                check=False,
                cwd=cwd,
                preexec_fn=_posix_limits(),
            )
    except subprocess.TimeoutExpired as exc:
        raise MediaToolTimeout(f"{name} timed out after {timeout_s:.0f} s") from exc
    if proc.returncode != 0:
        raise MediaToolError(f"{name} exited with {proc.returncode}: {_tail(proc.stderr)}")
    return proc.stdout


def iter_raw_frames(
    args: Sequence[str], width: int, height: int, *, timeout_s: float
) -> Iterator[NDArray[np.uint8]]:
    """Stream ``rgb24`` frames that FFmpeg writes to stdout, one ``(height, width, 3)`` array each.

    ``args`` must end with ``-f rawvideo -pix_fmt rgb24 -``. The process is killed if the consumer
    stops early or the timeout passes.
    """
    frame_bytes = width * height * 3
    proc = subprocess.Popen(  # list form, no shell
        _command("ffmpeg", args),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        preexec_fn=_posix_limits(),
    )
    timed_out = threading.Event()

    def _kill() -> None:
        timed_out.set()
        proc.kill()

    timer = threading.Timer(timeout_s, _kill)
    timer.daemon = True
    timer.start()
    finished = False
    try:
        if proc.stdout is None:
            raise MediaToolError("ffmpeg produced no output pipe")
        while len(buf := proc.stdout.read(frame_bytes)) == frame_bytes:
            yield np.frombuffer(buf, dtype=np.uint8).reshape(height, width, 3)
        finished = True
    finally:
        timer.cancel()
        if proc.poll() is None:
            proc.kill()
        _, stderr = proc.communicate()
        if timed_out.is_set():
            raise MediaToolTimeout(f"ffmpeg frame stream timed out after {timeout_s:.0f} s")
        if finished and proc.returncode != 0:
            raise MediaToolError(f"ffmpeg exited with {proc.returncode}: {_tail(stderr)}")
