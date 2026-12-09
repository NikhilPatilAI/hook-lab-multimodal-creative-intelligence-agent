"""A small valid timeline for tests that do not need a real video."""

from __future__ import annotations

from hooklab_core.perception.schema import (
    AudioResult,
    Evidence,
    StageRun,
    Timeline,
    VideoInfo,
    Window,
)


def make_timeline(sha: str = "a" * 64, *, warnings: list[str] | None = None) -> Timeline:
    return Timeline(
        video=VideoInfo(
            sha256=sha,
            filename="clip.mp4",
            duration_s=6.0,
            width=720,
            height=1280,
            fps=30.0,
            has_audio=True,
            orientation="portrait",
            container="isobmff",
            video_codec="h264",
            audio_codec="aac",
        ),
        hook_horizon_s=5.0,
        window_s=0.5,
        windows=[
            Window(
                index=0,
                start=0.0,
                end=0.5,
                motion=0.0,
                brightness=0.2,
                colorfulness=0.0,
                loudness_dbfs=-60.0,
                has_speech=False,
                has_text=False,
                has_face=False,
                cut_count=0,
                dead=True,
            )
        ],
        cuts=[],
        transcript=None,
        ocr=[],
        faces=[],
        audio=AudioResult(
            has_audio=True,
            leading_silence_s=3.0,
            window_dbfs=[-60.0],
            mean_dbfs=-30.0,
            peak_dbfs=-3.0,
            slope_db_per_s=1.0,
        ),
        evidence=[
            Evidence(
                id="ev.leading_silence",
                kind="leading_silence",
                label="Leading silence",
                t=0.0,
                value=3.0,
                unit="s",
                detail="No sound for the first 3.0 s.",
            )
        ],
        stages=[
            StageRun(
                name="validate", engine="ffprobe", version="validate-1", status="ok", seconds=0.1
            )
        ],
        warnings=warnings or [],
    )
