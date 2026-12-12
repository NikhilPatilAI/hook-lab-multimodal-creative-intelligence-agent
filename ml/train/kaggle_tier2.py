"""Run Tier 2 on Kaggle (2 x T4) from the laptop with the official Kaggle CLI.

    uv run --with kaggle python ml/train/kaggle_tier2.py dataset          # upload the data pack
    uv run --with kaggle python ml/train/kaggle_tier2.py push probe       # or sweep, train
    uv run --with kaggle python ml/train/kaggle_tier2.py status probe
    uv run --with kaggle python ml/train/kaggle_tier2.py pull probe

The data pack (ml/data/tier2_pack.py: derived frames and text, never clips) goes up as a private
dataset. Each job pushes a private script kernel: a copy of ml/train/tier2.py with ``KAGGLE_JOB``
filled in, because script kernels take no arguments. The Kaggle token stays in ~/.kaggle (placed by
the owner); this script never reads it. The account name comes from ``kaggle config view``.
Outputs land in data/models/tier2_runs/<job>/ (gitignored).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PACK = ROOT / "data" / "tier2_pack"
BUILD = ROOT / "data" / "kaggle_build"
RUNS = ROOT / "data" / "models" / "tier2_runs"
DATASET = "hooklab-snapugc-tier2"
ACCELERATOR = "NvidiaTeslaT4"  # GPU T4 x2
TIMEOUT_S = 12 * 3600

JOBS: dict[str, dict[str, Any]] = {
    "probe": {
        "mode": "probe",
        "models": ["Qwen/Qwen3-VL-2B-Instruct", "Qwen/Qwen3.5-2B", "Qwen/Qwen3.5-0.8B"],
        "batches": [1, 2, 4],
        "steps": 3,
    },
    # ADR 0016: Qwen3-VL-2B fits batch 2 on a T4 (13.2 GB peak, 18 min an epoch). Two learning
    # rates, one per GPU; the run is chosen on the train holdout, val and test stay untouched.
    "train": {
        "mode": "sweep",
        "predict": True,
        "config": {
            "model": "Qwen/Qwen3-VL-2B-Instruct",
            "frames": 8,
            "lora_rank": 16,
            "lora_alpha": 32,
            "batch": 2,
            "accum": 4,
            "epochs": 3,
        },
        "grid": {"lr": [1e-4, 2e-4]},
    },
}


def _kaggle(*args: str, capture: bool = False) -> str:
    proc = subprocess.run(
        ["kaggle", *args],  # noqa: S607 (the official CLI, put on PATH by uv --with kaggle)
        check=True,
        text=True,
        capture_output=capture,
        timeout=3600,
    )
    return proc.stdout if capture else ""


def user() -> str:
    match = re.search(r"username:\s*(\S+)", _kaggle("config", "view", capture=True))
    if match is None:
        raise SystemExit("no Kaggle username: is the token in ~/.kaggle?")
    return match.group(1)


def upload_dataset() -> None:
    if not (PACK / "rows.jsonl").exists():
        raise SystemExit("build the pack first: uv run python ml/data/tier2_pack.py")
    meta = {"title": DATASET, "id": f"{user()}/{DATASET}", "licenses": [{"name": "other"}]}
    (PACK / "dataset-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    existing = _kaggle("datasets", "list", "--mine", "-s", DATASET, capture=True)
    if DATASET in existing:
        _kaggle("datasets", "version", "-p", str(PACK), "-m", "rebuilt pack", "--dir-mode", "zip")
    else:  # private unless --public is passed
        _kaggle("datasets", "create", "-p", str(PACK), "--dir-mode", "zip")


def push(job_name: str, job: dict[str, Any]) -> None:
    owner = user()
    folder = BUILD / job_name
    folder.mkdir(parents=True, exist_ok=True)
    source = (ROOT / "ml" / "train" / "tier2.py").read_text(encoding="utf-8")
    marker = "KAGGLE_JOB: dict[str, Any] = {}"
    if source.count(marker) != 1:
        raise SystemExit("tier2.py lost its KAGGLE_JOB marker")
    filled = source.replace(marker, f"KAGGLE_JOB: dict[str, Any] = json.loads({json.dumps(job)!r})")
    (folder / "tier2.py").write_text(filled, encoding="utf-8")
    meta = {
        "id": f"{owner}/hooklab-tier2-{job_name}",
        "title": f"hooklab-tier2-{job_name}",
        "code_file": "tier2.py",
        "language": "python",
        "kernel_type": "script",
        "is_private": True,
        "enable_gpu": True,
        "enable_internet": True,
        "dataset_sources": [f"{owner}/{DATASET}"],
        "competition_sources": [],
        "kernel_sources": [],
    }
    (folder / "kernel-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    _kaggle(
        "kernels", "push", "-p", str(folder), "--accelerator", ACCELERATOR, "-t", str(TIMEOUT_S)
    )


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    command = sys.argv[1]
    if command == "dataset":
        upload_dataset()
        return 0
    name = sys.argv[2] if len(sys.argv) > 2 else "probe"
    kernel = f"{user()}/hooklab-tier2-{name}"
    if command == "push":
        job = JOBS.get(name)
        if job is None and len(sys.argv) > 3:
            job = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))
        if job is None:
            raise SystemExit(f"unknown job {name}: give a job JSON file as the third argument")
        push(name, job)
    elif command == "status":
        print(_kaggle("kernels", "status", kernel, capture=True).strip())
    elif command == "pull":
        out = RUNS / name
        out.mkdir(parents=True, exist_ok=True)
        _kaggle("kernels", "output", kernel, "-p", str(out))
        print(f"outputs in {out}")
    else:
        raise SystemExit(f"unknown command {command}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
