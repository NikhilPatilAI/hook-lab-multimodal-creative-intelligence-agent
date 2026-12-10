"""Synthetic test videos, rendered with FFmpeg lavfi sources, drawtext and offline TTS.

No real people, no downloaded footage (AGENTS.md rule 12). Each spec documents the hook behaviour
it exercises; the manifest records what was actually rendered (for example the measured speech
onset, which includes the TTS voice's own lead in), so tests compare perception with ground truth.
"""

from __future__ import annotations

import dataclasses
import hashlib
import io
import json
import shutil
import tempfile
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict

from hooklab_core.media.ffmpeg import QUIET, run_tool
from hooklab_core.perception.audio import leading_silence_s, read_wav_mono
from hooklab_core.synth.tts import PiperTts

FIXTURE_VERSION: Final = "1"
FPS: Final = 30
FONTS: Final = {"latin": "NotoSans-Bold.ttf", "devanagari": "NotoSansDevanagari-Bold.ttf"}

Script = Literal["latin", "devanagari"]


@dataclass(frozen=True, slots=True)
class Shot:
    source: str  # an FFmpeg lavfi source with its options, without size, rate and duration
    duration_s: float


# FFmpeg drawtext in our build lays out glyphs without Indic shaping: a pre-base vowel sign
# (U+093F, the "i" of "din") lands after its consonant and conjuncts through the virama (U+094D)
# stay apart. Such captions are drawn with Pillow and raqm (HarfBuzz) into a PNG instead, and the
# PNG is overlaid by FFmpeg, so the frame shows the text as a reader would see it.
_NEEDS_INDIC_SHAPING: Final = frozenset({chr(0x093F), chr(0x094D)})


def drawtext_can_render(text: str) -> bool:
    """Whether FFmpeg drawtext draws ``text`` as a reader would see it."""
    return not (_NEEDS_INDIC_SHAPING & set(text))


@dataclass(frozen=True, slots=True)
class Caption:
    text: str
    start: float
    end: float
    y: float  # vertical centre as a fraction of the frame height
    size: int = 64
    script: Script = "latin"

    @property
    def drawtext_ok(self) -> bool:
        return drawtext_can_render(self.text)


_BOX_PAD: Final = 24


def caption_png(caption: Caption, out: Path, *, max_width: int) -> Path:
    """Draw ``caption`` shaped by raqm (HarfBuzz) on the same translucent box drawtext uses.
    Text wider than ``max_width`` is drawn smaller, so the frame always shows all of it."""
    from PIL import Image, ImageDraw, ImageFont, features

    if not features.check("raqm"):
        raise RuntimeError("Pillow has no raqm here, so Devanagari would be drawn unshaped")
    font_file = files("hooklab_core") / "assets" / "fonts" / FONTS[caption.script]
    font_bytes = font_file.read_bytes()
    size = caption.size
    while True:
        font = ImageFont.truetype(io.BytesIO(font_bytes), size, layout_engine=ImageFont.Layout.RAQM)
        probe_draw = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
        left, top, right, bottom = probe_draw.textbbox((0, 0), caption.text, font=font)
        if right - left + 2 * _BOX_PAD <= max_width or size <= 12:
            break
        size -= 2
    width = int(right - left) + 2 * _BOX_PAD
    height = int(bottom - top) + 2 * _BOX_PAD
    image = Image.new("RGBA", (width, height), (0, 0, 0, 153))  # black@0.6, as drawtext's box
    ImageDraw.Draw(image).text(
        (_BOX_PAD - left, _BOX_PAD - top), caption.text, font=font, fill=(255, 255, 255, 255)
    )
    image.save(out)
    return out


@dataclass(frozen=True, slots=True)
class FixtureSpec:
    name: str
    purpose: str
    width: int
    height: int
    shots: tuple[Shot, ...]
    captions: tuple[Caption, ...] = ()
    speech: str | None = None
    speech_start_s: float = 0.0
    tone_start_s: float | None = None
    has_audio: bool = True

    @property
    def duration_s(self) -> float:
        return round(sum(s.duration_s for s in self.shots), 6)

    @property
    def cut_times(self) -> list[float]:
        times, t = [], 0.0
        for shot in self.shots[:-1]:
            t = round(t + shot.duration_s, 6)
            times.append(t)
        return times


FIXTURES: Final[tuple[FixtureSpec, ...]] = (
    FixtureSpec(
        name="slow_start",
        purpose=(
            "2.5 s of a still, silent, empty frame before anything happens: "
            "dead windows, late text and speech."
        ),
        width=720,
        height=1280,
        shots=(
            Shot("color=c=0x0b1020", 2.5),
            Shot("gradients=c0=0xff6a00:c1=0x7b2ff7:speed=0.05:seed=1", 6.5),
        ),
        captions=(Caption("How to fix a slow hook", 2.5, 9.0, 0.45, 56),),
        speech="Here is how to fix a slow hook in three simple steps.",
        speech_start_s=3.0,
    ),
    FixtureSpec(
        name="strong_start",
        purpose="Text, speech and cuts from the first second: no dead windows.",
        width=720,
        height=1280,
        shots=(
            Shot("gradients=c0=0xff2d55:c1=0xffd60a:speed=0.08:seed=2", 1.0),
            Shot("testsrc2", 1.0),
            Shot("gradients=c0=0x0a84ff:c1=0x30d158:speed=0.08:seed=3", 1.0),
            Shot("testsrc2", 5.0),
        ),
        captions=(Caption("STOP SCROLLING", 0.0, 8.0, 0.40, 72),),
        speech="Stop scrolling. This one change doubles your watch time.",
        speech_start_s=0.2,
    ),
    FixtureSpec(
        name="static_slide",
        purpose="A still slide with no audio stream and its text under the platform caption area.",
        width=720,
        height=1280,
        shots=(Shot("color=c=0x1f2937", 6.0),),
        captions=(Caption("3 tips for better Reels", 0.0, 6.0, 0.85, 52),),
        has_audio=False,
    ),
    FixtureSpec(
        name="hindi_text",
        purpose=(
            "Devanagari on-screen text and a tone but no speech "
            "(no permissively licensed Hindi TTS exists)."
        ),
        width=720,
        height=1280,
        shots=(Shot("gradients=c0=0x5e17eb:c1=0x00c2a8:speed=0.05:seed=4", 7.0),),
        captions=(Caption("आज हम सीखेंगे", 0.5, 7.0, 0.45, 80, "devanagari"),),
        tone_start_s=1.0,
    ),
    FixtureSpec(
        name="short_landscape",
        purpose="A 4 s landscape clip: a truncated window grid and no platform safe zone.",
        width=1280,
        height=720,
        shots=(
            Shot("testsrc2", 2.0),
            Shot("gradients=c0=0xbf5af2:c1=0x64d2ff:speed=0.08:seed=5", 2.0),
        ),
        captions=(Caption("Quick tip", 0.0, 4.0, 0.2, 64),),
        speech="Quick tip for landscape clips.",
        speech_start_s=0.5,
    ),
)


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CaptionInfo(_Frozen):
    text: str
    start: float
    end: float
    y: float
    script: Script


class FixtureFile(_Frozen):
    name: str
    file: str
    path: Path
    sha256: str
    width: int
    height: int
    duration_s: float
    has_audio: bool
    speech_text: str | None
    speech_onset_s: float | None
    tone_start_s: float | None
    cut_times: list[float]
    captions: list[CaptionInfo]
    tts: str | None


class FixtureManifest(_Frozen):
    version: str
    spec_hash: str
    fixtures: list[FixtureFile]


def lavfi_source(shot: Shot, width: int, height: int) -> str:
    """The lavfi input for one shot: a bare source takes ``=`` before its options, others ``:``."""
    sep = ":" if "=" in shot.source else "="
    return f"{shot.source}{sep}s={width}x{height}:r={FPS}:d={shot.duration_s}"


def spec_hash(specs: tuple[FixtureSpec, ...], tts_version: str) -> str:
    payload = json.dumps(
        [dataclasses.asdict(s) for s in specs] + [tts_version, FIXTURE_VERSION], sort_keys=True
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render_fixture(
    spec: FixtureSpec, out_dir: Path, *, tts: PiperTts | None, timeout_s: float = 300.0
) -> FixtureFile:
    """Render one fixture into ``out_dir``. Runs FFmpeg in a temporary directory with the fonts
    and caption files, so the filter graph only ever sees bare file names (no path escaping)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    w, h, dur = spec.width, spec.height, spec.duration_s
    font_dir = files("hooklab_core") / "assets" / "fonts"
    with tempfile.TemporaryDirectory(prefix="hooklab-fixture-") as tmpdir:
        tmp = Path(tmpdir)
        for font in FONTS.values():
            (tmp / font).write_bytes((font_dir / font).read_bytes())
        args: list[str] = [*QUIET, "-y"]
        for shot in spec.shots:
            args += ["-f", "lavfi", "-i", lavfi_source(shot, w, h)]
        pngs: dict[int, int] = {}  # caption index -> input index of its PNG
        for k, cap in enumerate(spec.captions):
            if not cap.drawtext_ok:
                caption_png(cap, tmp / f"cap{k}.png", max_width=w)
                pngs[k] = len(spec.shots) + len(pngs)
                args += ["-i", f"cap{k}.png"]
        n = len(spec.shots)
        filters = [
            "".join(f"[{i}:v]" for i in range(n)) + f"concat=n={n}:v=1:a=0,format=yuv420p[v0]"
        ]
        last = "v0"
        enable = "enable='between(t,{start},{end})'"
        for k, cap in enumerate(spec.captions):
            if k in pngs:
                filters.append(
                    f"[{last}][{pngs[k]}:v]overlay=x=(W-w)/2:y=H*{cap.y}-h/2"
                    f":{enable.format(start=cap.start, end=cap.end)}[v{k + 1}]"
                )
                last = f"v{k + 1}"
                continue
            (tmp / f"cap{k}.txt").write_text(cap.text, encoding="utf-8")
            filters.append(
                f"[{last}]drawtext=fontfile={FONTS[cap.script]}:textfile=cap{k}.txt:fontsize={cap.size}:fontcolor=white"
                f":box=1:boxcolor=black@0.6:boxborderw=24:x=(w-text_w)/2:y=h*{cap.y}-text_h/2"
                f":enable='between(t,{cap.start},{cap.end})'[v{k + 1}]"
            )
            last = f"v{k + 1}"
        speech_onset: float | None = None
        tts_version: str | None = None
        if spec.has_audio:
            idx = n + len(pngs)
            args += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono"]
            filters.append(f"[{idx}:a]atrim=0:{dur}[a_base]")
            parts = ["[a_base]"]
            idx += 1
            if spec.speech is not None and tts is not None:
                wav = tmp / "speech.wav"
                tts.synthesize(spec.speech, wav)
                samples, rate = read_wav_mono(wav)
                speech_onset = round(spec.speech_start_s + leading_silence_s(samples, rate), 3)
                tts_version = tts.version
                args += ["-i", str(wav)]
                filters.append(
                    f"[{idx}:a]aresample=48000,"
                    f"adelay={round(spec.speech_start_s * 1000)}:all=1[a_speech]"
                )
                parts.append("[a_speech]")
                idx += 1
            if spec.tone_start_s is not None:
                args += [
                    "-f",
                    "lavfi",
                    "-i",
                    f"sine=frequency=440:sample_rate=48000:duration={dur - spec.tone_start_s}",
                ]
                filters.append(
                    f"[{idx}:a]volume=0.3,adelay={round(spec.tone_start_s * 1000)}:all=1[a_tone]"
                )
                parts.append("[a_tone]")
            filters.append(
                f"{''.join(parts)}amix=inputs={len(parts)}:duration=first:normalize=0[a]"
            )
        rendered = tmp / f"{spec.name}.mp4"
        args += ["-filter_complex", ";".join(filters), "-map", f"[{last}]"]
        args += (
            ["-map", "[a]", "-c:a", "aac", "-b:a", "96k", "-ac", "1"] if spec.has_audio else ["-an"]
        )
        args += [
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(FPS),
        ]
        args += ["-t", f"{dur}", "-movflags", "+faststart", rendered.name]
        run_tool("ffmpeg", args, cwd=tmp, timeout_s=timeout_s)
        target = out_dir / rendered.name
        shutil.move(rendered, target)
    return FixtureFile(
        name=spec.name,
        file=target.name,
        path=target.resolve(),
        sha256=_sha256(target),
        width=w,
        height=h,
        duration_s=dur,
        has_audio=spec.has_audio,
        speech_text=spec.speech if speech_onset is not None else None,
        speech_onset_s=speech_onset,
        tone_start_s=spec.tone_start_s,
        cut_times=spec.cut_times,
        captions=[
            CaptionInfo(text=c.text, start=c.start, end=c.end, y=c.y, script=c.script)
            for c in spec.captions
        ],
        tts=tts_version,
    )


def build_fixtures(
    out_dir: Path,
    *,
    specs: tuple[FixtureSpec, ...] = FIXTURES,
    tts: PiperTts | None,
    force: bool = False,
) -> FixtureManifest:
    """Render every fixture unless an up to date manifest says they already exist."""
    out_dir.mkdir(parents=True, exist_ok=True)
    digest = spec_hash(specs, tts.version if tts is not None else "none")
    manifest_path = out_dir / "manifest.json"
    if not force and manifest_path.is_file():
        try:
            existing = FixtureManifest.model_validate_json(
                manifest_path.read_text(encoding="utf-8")
            )
        except ValueError:
            existing = None
        if (
            existing is not None
            and existing.spec_hash == digest
            and all(f.path.is_file() for f in existing.fixtures)
        ):
            return existing
    manifest = FixtureManifest(
        version=FIXTURE_VERSION,
        spec_hash=digest,
        fixtures=[render_fixture(s, out_dir, tts=tts) for s in specs],
    )
    manifest_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8", newline="\n")
    return manifest
