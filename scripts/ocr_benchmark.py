"""OCR benchmark: character error rate and latency on synthetic frames with known text.

Renders 60 single frames (720x1280): Latin hooks, Devanagari, Roman Hinglish and mixed lines, four
sizes, four FFmpeg backgrounds, with and without a text box. No real footage. The text is drawn
with Pillow and raqm (HarfBuzz shaping): FFmpeg drawtext in our build does not apply Indic shaping,
so it would put the vowel sign of "दिन" after the next letter and the image would no longer show
the ground truth text.

Engines:
* rapidocr-dual: Hook Lab's engine (PP-OCRv6 detector, PP-OCRv5 English + Devanagari recognizers).
* rapidocr-en: the same detector with only the English recognizer (shows what Devanagari costs).
* paddleocr: PaddleOCR 3.8.0 on PaddlePaddle 3.3.1 with the same PP-OCRv5 mobile recognizers and
  Hook Lab's per line rules (scripts/ocr_paddle_runner.py), run in an isolated uv environment so
  it never enters the Hook Lab lock file. Skip with --no-paddle.

Run: uv run python scripts/ocr_benchmark.py
Writes evals/results/ocr_benchmark.json and evals/results/ocr_benchmark.md.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import unicodedata
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from importlib.metadata import version as package_version
from importlib.resources import as_file, files
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont, features

from hooklab_core.config import Settings
from hooklab_core.media.ffmpeg import QUIET, iter_raw_frames, run_tool
from hooklab_core.perception.ocr import RapidOcrEngine

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "evals" / "results"
WORK = ROOT / "data" / "ocr_bench"
PADDLE = ("paddleocr==3.8.0", "paddlepaddle==3.3.1")
W, H = 720, 1280
MODELS = {
    "rapidocr-dual": "PP-OCRv6 det small, PP-OCRv5 mobile rec en and devanagari (ONNX Runtime)",
    "rapidocr-en": "PP-OCRv6 det small, PP-OCRv5 mobile rec en (ONNX Runtime)",
    "paddleocr": (
        "PP-OCRv5 mobile det, PP-OCRv5 mobile rec en and devanagari (PaddlePaddle runtime); "
        "oneDNN off because PaddlePaddle 3.3.1 fails with it on this CPU"
    ),
}

LATIN = [
    "STOP SCROLLING",
    "3 tips for better Reels",
    "Watch till the end",
    "This changed everything",
    "Day 1 of 30",
    "Rs 499 only",
    "How I grew to 10K",
    "Do not make this mistake",
    "POV: you just moved",
    "Save this for later",
    "The secret nobody tells you",
    "Wait for it",
    "Before vs After",
    "Try this hack today",
    "Part 2",
]
DEVANAGARI = [
    "आज हम सीखेंगे",
    "बहुत अच्छा",
    "यह गलती मत करना",
    "अंत तक देखें",
    "पांच मिनट में",
    "सबसे आसान तरीका",
    "दिन १ से ३०",
    "मेरा राज़",
    "इसे सेव करो",
    "क्या आप जानते हैं",
    "नया तरीका",
    "सिर्फ़ ४९९ रुपये",
    "मुंबई की सैर",
    "घर पर बनाएं",
    "पूरा वीडियो देखो",
]
HINGLISH = [
    "Aaj hum seekhenge",
    "Bahut aasaan hai",
    "Yeh galti mat karna",
    "End tak dekho",
    "Sirf 5 minute mein",
    "Ghar pe banao",
    "Kya aap jaante ho",
    "Naya tarika try karo",
    "Paisa vasool",
    "Mumbai ki sair",
    "Isko save karo",
    "Pura video dekho",
    "Sabse easy hack",
    "Mera secret",
    "Kal se shuru",
]
MIXED = [
    "Reels के 5 tips",
    "Day 1 का plan",
    "सबसे easy hack",
    "Budget में trip",
    "Gym के बाद meal",
    "Office वाला look",
    "Weekend का vlog",
    "सिर्फ़ 5 minute",
    "Exam से पहले",
    "Delhi की sardi",
    "Mom का reaction",
    "पहला salary day",
    "Startup की कहानी",
    "Rain में chai",
    "Diwali special",
]
BACKGROUNDS = [
    ("dark", "color=c=0x111827:s=720x1280", "white"),
    ("gradient", "gradients=s=720x1280:c0=0xff6a00:c1=0x7b2ff7:seed=7", "white"),
    ("busy", "mandelbrot=s=720x1280", "white"),
    ("light", "color=c=0xf5f5f4:s=720x1280", "black"),
]
SIZES = [40, 56, 72, 96]


def cases() -> list[dict[str, Any]]:
    items = [(t, "latin") for t in LATIN] + [(t, "devanagari") for t in DEVANAGARI]
    items += [(t, "hinglish") for t in HINGLISH] + [(t, "mixed") for t in MIXED]
    out = []
    for i, (text, kind) in enumerate(items):
        bg_name, bg, color = BACKGROUNDS[i % 4]
        out.append(
            {
                "id": f"{kind}-{i:02d}",
                "kind": kind,
                "text": text,
                "background": bg_name,
                "lavfi": bg,
                "color": color,
                "size": SIZES[(i // 4) % 4],
                "boxed": i % 3 != 2,
                "y": (0.2, 0.45, 0.7)[i % 3],
            }
        )
    return out


def render(case: dict[str, Any], out: Path, tmp: Path) -> None:
    background = tmp / "bg.png"
    run_tool(
        "ffmpeg",
        [*QUIET, "-y", "-f", "lavfi", "-i", case["lavfi"], "-frames:v", "1", str(background)],
        timeout_s=60,
    )
    name = (
        "NotoSans-Bold.ttf"
        if case["kind"] in {"latin", "hinglish"}
        else "NotoSansDevanagari-Bold.ttf"
    )
    with Image.open(background) as bg:
        image = bg.convert("RGB")
    draw = ImageDraw.Draw(image, "RGBA")
    # Shrink a line that would not fit 90% of the frame width: text cut off by the frame edge is
    # not in the image, so no engine could read it. The size actually drawn is recorded.
    size = case["size"]
    with as_file(files("hooklab_core") / "assets" / "fonts" / name) as font_path:
        while True:
            font = ImageFont.truetype(str(font_path), size, layout_engine=ImageFont.Layout.RAQM)
            left, top, right, bottom = draw.textbbox((0, 0), case["text"], font=font)
            if right - left <= 0.9 * W or size <= 24:
                break
            size -= 4
    case["drawn_size"] = size
    x = (W - (right - left)) / 2 - left
    y = H * case["y"] - (bottom - top) / 2 - top
    if case["boxed"]:
        fill = (0, 0, 0, 153) if case["color"] == "white" else (255, 255, 255, 153)
        pad = 20
        draw.rectangle(
            (x + left - pad, y + top - pad, x + right + pad, y + bottom + pad), fill=fill
        )
    draw.text((x, y), case["text"], font=font, fill=case["color"])
    image.save(out)


def load_rgb(path: Path) -> np.ndarray:
    args = [*QUIET, "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    return next(iter_raw_frames(args, W, H, timeout_s=60))


def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def levenshtein(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def cer(pred: str, truth: str) -> float:
    p, t = normalize(pred), normalize(truth)
    return levenshtein(p, t) / max(1, len(t))


def join_lines(items: Sequence[tuple[Sequence[Sequence[float]], str]]) -> str:
    """Reading order: rows by vertical centre, then left to right."""
    boxes = []
    for quad, text in items:
        pts = np.asarray(quad, dtype=float)
        boxes.append((pts[:, 1].mean(), pts[:, 1].max() - pts[:, 1].min(), pts[:, 0].min(), text))
    boxes.sort()
    rows: list[list[tuple[float, float, float, str]]] = []
    for b in boxes:
        if rows and abs(b[0] - rows[-1][0][0]) < 0.5 * max(b[1], rows[-1][0][1]):
            rows[-1].append(b)
        else:
            rows.append([b])
    return " ".join(" ".join(t for *_, t in sorted(row, key=lambda r: r[2])) for row in rows)


def run_engine(
    name: str, read: Callable[[np.ndarray], str], data: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    read(load_rgb(Path(data[0]["image"])))  # warm up: model loading is not latency
    rows = []
    for case in data:
        rgb = load_rgb(Path(case["image"]))
        start = time.perf_counter()
        text = read(rgb)
        rows.append({"id": case["id"], "pred": text, "seconds": time.perf_counter() - start})
        print(f"  {name:<14} {case['id']:<14} {cer(text, case['text']):.2f}  {text}")
    return rows


def run_paddle(data_file: Path, out_file: Path) -> None:
    uv = shutil.which("uv")
    if uv is None:
        raise RuntimeError("uv is not on PATH")
    runner = ROOT / "scripts" / "ocr_paddle_runner.py"
    cmd = [uv, "run", "--isolated", "--no-project", "--python", "3.13"]
    for pin in PADDLE:
        cmd += ["--with", pin]
    cmd += ["python", "-I", str(runner), str(data_file), str(out_file)]
    env = {
        **os.environ,
        "PYTHONIOENCODING": "utf-8",
        "PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK": "True",
    }
    subprocess.run(cmd, check=True, timeout=3600, env=env)


def summarize(data: list[dict[str, Any]], rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_id = {r["id"]: r for r in rows}
    kinds: dict[str, dict[str, Any]] = {}
    for kind in ("latin", "devanagari", "hinglish", "mixed", "all"):
        subset = [c for c in data if kind in {"all", c["kind"]}]
        errors = [cer(by_id[c["id"]]["pred"], c["text"]) for c in subset]
        exact = [normalize(by_id[c["id"]]["pred"]) == normalize(c["text"]) for c in subset]
        kinds[kind] = {
            "n": len(subset),
            "mean_cer": round(statistics.fmean(errors), 4),
            "median_cer": round(statistics.median(errors), 4),
            "exact_match": round(sum(exact) / len(exact), 4),
        }
    secs = sorted(r["seconds"] for r in rows)
    return {
        "predictions": [
            {
                "id": c["id"],
                "pred": by_id[c["id"]]["pred"],
                "cer": round(cer(by_id[c["id"]]["pred"], c["text"]), 4),
            }
            for c in data
        ],
        "by_kind": kinds,
        "latency_s": {
            "median": round(statistics.median(secs), 3),
            "p90": round(secs[min(len(secs) - 1, int(0.9 * len(secs)))], 3),
        },
    }


def markdown(report: dict[str, Any]) -> str:
    lines = [
        "# OCR benchmark",
        "",
        f"Generated by `scripts/ocr_benchmark.py` on {report['date']} ({report['machine']}).",
        f"{report['n_cases']} synthetic 720x1280 frames with known text (shaped with HarfBuzz",
        "through Pillow and raqm); CER is character",
        "error rate (lower is better), exact is the share of frames read perfectly, latency is",
        "per frame after warm up.",
        "",
        "| Engine | All CER | Latin | Devanagari | Roman Hinglish | Mixed | Exact (all) "
        "| Median s | p90 s |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name, res in report["engines"].items():
        if "error" in res:
            lines.append(f"| {name} | failed: {res['error']} |||||||")
            continue
        k = res["by_kind"]
        lines.append(
            f"| {name} | {k['all']['mean_cer']:.3f} | {k['latin']['mean_cer']:.3f}"
            f" | {k['devanagari']['mean_cer']:.3f} | {k['hinglish']['mean_cer']:.3f}"
            f" | {k['mixed']['mean_cer']:.3f} | {k['all']['exact_match']:.2f}"
            f" | {res['latency_s']['median']:.2f} | {res['latency_s']['p90']:.2f} |"
        )
    lines += ["", "Models:", ""]
    lines += [f"* {name}: {desc}" for name, desc in report["models"].items()]
    lines += ["", "Versions: " + ", ".join(f"{k} {v}" for k, v in report["versions"].items()), ""]
    return "\n".join(lines)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--no-paddle", action="store_true", help="Skip the PaddleOCR run.")
    args = parser.parse_args()
    if not features.check("raqm"):
        raise SystemExit("Pillow has no raqm here, so Devanagari would be drawn unshaped.")

    WORK.mkdir(parents=True, exist_ok=True)
    data = cases()
    with tempfile.TemporaryDirectory(prefix="hooklab-ocrbench-") as tmpdir:
        for case in data:
            path = WORK / f"{case['id']}.png"
            render(case, path, Path(tmpdir))
            case["image"] = str(path)
    (WORK / "cases.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    settings = Settings()
    dual = RapidOcrEngine(settings.cache_dir)

    def read_dual(rgb: np.ndarray) -> str:
        return join_lines([(q, t) for q, t, _ in dual.read(rgb)])

    english = RapidOcrEngine(settings.cache_dir)

    def read_english(rgb: np.ndarray) -> str:
        engines = english._load()
        import cv2

        res = engines["latin"](
            cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), use_det=True, use_cls=False, use_rec=True
        )
        if getattr(res, "txts", None) is None:
            return ""
        return join_lines(list(zip(res.boxes, res.txts, strict=True)))

    engines: dict[str, Any] = {}
    versions = {
        "rapidocr": package_version("rapidocr"),
        "onnxruntime": package_version("onnxruntime"),
        "pillow (text rendering)": package_version("pillow"),
        "raqm": str(features.version("raqm")),
    }
    for name, fn in (("rapidocr-dual", read_dual), ("rapidocr-en", read_english)):
        print(name)
        engines[name] = summarize(data, run_engine(name, fn, data))
    if not args.no_paddle:
        print("paddleocr (isolated env, first run installs PaddlePaddle and downloads models)")
        out = WORK / "paddle_rows.json"
        out.unlink(missing_ok=True)
        try:
            run_paddle(WORK / "cases.json", out)
            engines["paddleocr"] = summarize(data, json.loads(out.read_text(encoding="utf-8")))
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            engines["paddleocr"] = {"error": f"{type(exc).__name__} (see the console log)"}
        versions.update(dict(p.split("==") for p in PADDLE))

    report = {
        "date": datetime.now(UTC).strftime("%Y-%m-%d"),
        "machine": (
            f"{platform.system()} {platform.machine()}, {os.cpu_count()} logical CPUs, CPU only"
        ),
        "n_cases": len(data),
        "cases": [
            {k: c[k] for k in ("id", "kind", "text", "background", "size", "drawn_size", "boxed")}
            for c in data
        ],
        "engines": engines,
        "models": {name: MODELS[name] for name in engines},
        "versions": versions,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "ocr_benchmark.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (RESULTS / "ocr_benchmark.md").write_text(markdown(report), encoding="utf-8", newline="\n")
    print(markdown(report))


if __name__ == "__main__":
    main()
