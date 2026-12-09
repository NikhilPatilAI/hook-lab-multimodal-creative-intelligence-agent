"""Safe FFmpeg and ffprobe execution.

Rules (AGENTS.md, FFmpeg safety): argument lists only, never ``shell=True``; every call has a
timeout; stdin is closed; a stuck process is killed. Callers own their temporary directories and
clean them up.
"""

from __future__ import annotations

import shutil
import subprocess
import threading
from collections.abc import Iterator, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Final, Literal

import numpy as np
from numpy.typing import NDArray

Tool = Literal["ffmpeg", "ffprobe"]
QUIET: Final = ("-nostdin", "-hide_banner", "-loglevel", "error")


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
    cmd = [tool_path(name), *args]
    try:
        if input_bytes is None:
            proc = subprocess.run(
                cmd,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=timeout_s,
                check=False,
                cwd=cwd,
            )
        else:
            proc = subprocess.run(
                cmd, input=input_bytes, capture_output=True, timeout=timeout_s, check=False, cwd=cwd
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
        [tool_path("ffmpeg"), *args],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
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
