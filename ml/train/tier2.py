"""Train and probe Tier 2 (spec D5): a small vision language model with LoRA and a regression head.

The model sees 8 frames of the first 5 s (or 4, a sweep option) as images and the fixed text
template from hooklab_core.modeling.tier2, built by ml/data/tier2_pack.py. It does not generate the
number as text: a linear head on the mean-pooled final hidden states predicts the label (ADR 0016),
trained with MSE on the 0..1 scale plus the Tier 1 pairwise ranking loss. LoRA sits on the language
model's attention and MLP projections; the vision tower is frozen.

One file that runs unchanged on Kaggle, Colab or an Azure GPU VM, and on a CPU for a smoke check.
Kaggle script kernels take no arguments, so ml/train/kaggle_tier2.py writes the job into
``KAGGLE_JOB`` below in the copy it pushes.

Modes:
* ``probe``: time and peak memory of a few training steps for each model, nothing saved.
* ``train``: fit on train minus the early-stopping rows, keep the epoch with the best holdout
  Spearman, write holdout metrics; with ``predict`` also the val and test predictions. Test
  predictions are only scored by ml/eval/tier2.py, once, on the laptop.
* ``sweep``: train configs from a grid, one per GPU at a time, holdout metrics only.

Fp16 autocast with fp32 LoRA and head weights and a gradient scaler: the T4 has no bf16. A
checkpoint is written every epoch and a rerun resumes from it.

    uv run --group train --with transformers==5.27.1 --with peft==0.22.0 \\
        python ml/train/tier2.py --mode train --smoke --model Qwen/Qwen3.5-0.8B
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import os
import random
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

KAGGLE_JOB: dict[str, Any] = {}  # filled in by ml/train/kaggle_tier2.py in the pushed copy

PINNED = {"transformers": "5.27.1", "peft": "0.22.0"}
REVISIONS = {
    "Qwen/Qwen3-VL-2B-Instruct": "89644892e4d85e24eaac8bacfd4f463576704203",
    "Qwen/Qwen3.5-2B": "15852e8c16360a2fea060d615a32b45270f8a8fc",
    "Qwen/Qwen3.5-0.8B": "2fc06364715b967f1860aea9cf38778875588b17",
}
LORA_TARGETS = r".*language_model.*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)"
MARGIN = 5.0  # rank points: closer pairs carry no ranking signal (as Tier 1)


@dataclass
class Config:
    model: str = "Qwen/Qwen3-VL-2B-Instruct"
    frames: int = 8
    lora_rank: int = 16
    lora_alpha: int = 32
    lora_dropout: float = 0.05
    lr: float = 2e-4
    head_lr: float = 1e-3
    weight_decay: float = 0.01
    rank_weight: float = 0.2
    epochs: int = 3
    batch: int = 4
    accum: int = 2
    warmup: float = 0.06
    seed: int = 20261212
    four_bit: bool = False
    max_steps: int | None = None  # smoke and probe runs stop early
    extra: dict[str, Any] = field(default_factory=dict)


def _ensure_packages() -> None:
    """On a hosted notebook, install the pinned versions if the image has others."""
    from importlib.metadata import PackageNotFoundError, version

    wanted = []
    for name, pin in PINNED.items():
        try:
            if version(name) != pin:
                wanted.append(f"{name}=={pin}")
        except PackageNotFoundError:
            wanted.append(f"{name}=={pin}")
    if wanted and (os.environ.get("KAGGLE_KERNEL_RUN_TYPE") or os.environ.get("COLAB_RELEASE_TAG")):
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", *wanted], check=True)


def _default_paths() -> tuple[Path, Path]:
    kaggle = Path("/kaggle/input")
    if kaggle.exists():
        packs = sorted(kaggle.glob("**/rows.jsonl"))
        if packs:
            return packs[0].parent, Path("/kaggle/working")
    root = Path(__file__).resolve().parents[2]
    return root / "data" / "tier2_pack", root / "data" / "models" / "tier2_runs"


def frames_root(data: Path, scratch: Path) -> Path:
    """The folder that holds ``frames/``: the pack itself, or ``frames.zip`` unpacked once into
    ``scratch`` (a hosted dataset may keep the folder zipped)."""
    if (data / "frames").is_dir():
        return data
    for archive in (data / "frames.zip", *sorted(data.glob("**/frames.zip"))):
        if archive.exists():
            target = scratch / "pack"
            if not (target / "frames").is_dir():
                import zipfile

                with zipfile.ZipFile(archive) as zf:
                    zf.extractall(target / "frames")
                nested = target / "frames" / "frames"
                if nested.is_dir():  # the zip may hold the folder itself
                    nested.rename(target / "frames_tmp")
                    (target / "frames").rmdir()
                    (target / "frames_tmp").rename(target / "frames")
            return target
    for found in sorted(data.glob("**/frames")):
        if found.is_dir():
            return found.parent
    raise FileNotFoundError(f"no frames/ or frames.zip under {data}")


def load_rows(data: Path) -> list[dict[str, Any]]:
    lines = (data / "rows.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def pick_frames(paths: list[str], n: int) -> list[str]:
    """``n`` of the 8 frames, evenly spread (4 frames: the 2nd, 4th, 6th and 8th)."""
    if n >= len(paths):
        return paths
    step = len(paths) / n
    return [paths[int((i + 1) * step) - 1] for i in range(n)]


def spearman(a: list[float], b: list[float]) -> float:
    import numpy as np
    from scipy.stats import spearmanr

    if len(a) < 3:
        return float("nan")
    return float(spearmanr(np.asarray(a), np.asarray(b)).statistic)


class Batcher:
    """Turns pack rows into model inputs with the model's own processor and chat template."""

    def __init__(self, processor: Any, data: Path, frames: int) -> None:
        self.processor = processor
        self.data = data
        self.frames = frames

    def __call__(self, rows: list[dict[str, Any]]) -> tuple[dict[str, Any], list[float]]:
        from PIL import Image

        prompts, images = [], []
        for row in rows:
            frame_paths = pick_frames(row["frames"], self.frames)
            content: list[dict[str, Any]] = [{"type": "image"} for _ in frame_paths]
            content.append({"type": "text", "text": row["text"]})
            prompts.append(
                self.processor.apply_chat_template(
                    [{"role": "user", "content": content}],
                    tokenize=False,
                    add_generation_prompt=False,
                )
            )
            images.append([Image.open(self.data / p).convert("RGB") for p in frame_paths])
        inputs = self.processor(text=prompts, images=images, return_tensors="pt", padding=True)
        return dict(inputs), [float(r["label"]) for r in rows]


def build(cfg: Config, device: str) -> tuple[Any, Any, Any]:
    """Base model with LoRA, the regression head and the processor."""
    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModel, AutoProcessor

    revision = REVISIONS.get(cfg.model)
    processor = AutoProcessor.from_pretrained(cfg.model, revision=revision)
    processor.tokenizer.padding_side = "right"
    kwargs: dict[str, Any] = {"revision": revision}
    if device == "cuda":
        kwargs["dtype"] = torch.float16
        if cfg.four_bit:
            from transformers import BitsAndBytesConfig

            kwargs["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=torch.float16,
            )
    else:
        kwargs["dtype"] = torch.float32
    base = AutoModel.from_pretrained(cfg.model, **kwargs)
    if device == "cuda" and not cfg.four_bit:
        base = base.to(device)
    base.config.use_cache = False
    base.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    base.enable_input_require_grads()
    lora = LoraConfig(
        r=cfg.lora_rank,
        lora_alpha=cfg.lora_alpha,
        lora_dropout=cfg.lora_dropout,
        target_modules=LORA_TARGETS,
        bias="none",
    )
    model = get_peft_model(base, lora)
    text_cfg = getattr(base.config, "text_config", base.config)
    head = torch.nn.Linear(int(text_cfg.hidden_size), 1).to(device=device, dtype=torch.float32)
    return model, head, processor


def forward(model: Any, head: Any, inputs: dict[str, Any], device: str) -> Any:
    import torch

    inputs = {k: v.to(device) if hasattr(v, "to") else v for k, v in inputs.items()}
    out = model(**inputs)
    hidden = out.last_hidden_state
    mask = inputs["attention_mask"].unsqueeze(-1).to(hidden.dtype)
    pooled = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1)
    return head(pooled.float()).squeeze(-1).to(torch.float32)


def loss_fn(z: Any, labels: list[float], rank_weight: float) -> Any:
    import torch

    target = torch.tensor([y / 100.0 for y in labels], dtype=torch.float32, device=z.device)
    loss = torch.nn.functional.mse_loss(torch.sigmoid(z), target)
    if rank_weight > 0:
        pairs = (target[:, None] - target[None, :]) > MARGIN / 100.0
        if bool(pairs.any()):
            diff = z[:, None] - z[None, :]
            loss = loss + rank_weight * torch.nn.functional.softplus(-diff[pairs]).mean()
    return loss


def predict(
    model: Any, head: Any, batcher: Batcher, rows: list[dict[str, Any]], cfg: Config, device: str
) -> list[float]:
    import torch

    model.eval()
    out: list[float] = []
    with torch.no_grad():
        for start in range(0, len(rows), cfg.batch):
            inputs, _labels = batcher(rows[start : start + cfg.batch])
            with torch.autocast(device_type=device, dtype=torch.float16, enabled=device == "cuda"):
                z = forward(model, head, inputs, device)
            out += (torch.sigmoid(z) * 100.0).tolist()
    model.train()
    return out


def train(
    cfg: Config, data: Path, out: Path, *, predict_splits: bool, device: str
) -> dict[str, Any]:
    import torch

    random.seed(cfg.seed)
    torch.manual_seed(cfg.seed)
    out.mkdir(parents=True, exist_ok=True)
    rows = load_rows(data)
    fit = [r for r in rows if r["split"] == "train" and not r["early_stop"]]
    hold = [r for r in rows if r["split"] == "train" and r["early_stop"]]
    if cfg.max_steps is not None:
        hold = hold[: max(cfg.batch * 2, 8)]
    model, head, processor = build(cfg, device)
    batcher = Batcher(processor, frames_root(data, out), cfg.frames)
    mean = sum(r["label"] for r in fit) / len(fit) / 100.0
    with torch.no_grad():
        head.weight.zero_()
        head.bias.fill_(math.log(mean / (1.0 - mean)))
    params = [
        {"params": [p for p in model.parameters() if p.requires_grad], "lr": cfg.lr},
        {"params": list(head.parameters()), "lr": cfg.head_lr},
    ]
    opt = torch.optim.AdamW(params, weight_decay=cfg.weight_decay)
    steps_per_epoch = math.ceil(len(fit) / (cfg.batch * cfg.accum))
    total = steps_per_epoch * cfg.epochs if cfg.max_steps is None else cfg.max_steps
    warm = max(1, int(total * cfg.warmup))

    def schedule(step: int) -> float:
        if step < warm:
            return (step + 1) / warm
        return 0.5 * (1 + math.cos(math.pi * (step - warm) / max(1, total - warm)))

    sched = torch.optim.lr_scheduler.LambdaLR(opt, schedule)
    scaler = torch.amp.GradScaler("cuda", enabled=device == "cuda")
    ckpt = out / "checkpoint.pt"
    history: list[dict[str, Any]] = []
    start_epoch, step, best = 0, 0, -math.inf
    if ckpt.exists():
        state = torch.load(ckpt, map_location=device, weights_only=False)
        model.load_state_dict(state["model"], strict=False)
        head.load_state_dict(state["head"])
        opt.load_state_dict(state["opt"])
        sched.load_state_dict(state["sched"])
        scaler.load_state_dict(state["scaler"])
        start_epoch, step, best, history = (
            state["epoch"] + 1,
            state["step"],
            state["best"],
            state["history"],
        )
        print(f"resumed after epoch {state['epoch']}", flush=True)
    model.train()
    started = time.time()
    for epoch in range(start_epoch, cfg.epochs):
        order = fit[:]
        random.Random(cfg.seed + epoch).shuffle(order)  # noqa: S311 (shuffling, not security)
        running, seen = 0.0, 0
        for micro, start in enumerate(range(0, len(order), cfg.batch)):
            inputs, labels = batcher(order[start : start + cfg.batch])
            with torch.autocast(device_type=device, dtype=torch.float16, enabled=device == "cuda"):
                z = forward(model, head, inputs, device)
            loss = loss_fn(z, labels, cfg.rank_weight)
            if not torch.isfinite(loss):
                raise FloatingPointError(f"loss is {loss.item()} at epoch {epoch} step {step}")
            scaler.scale(loss / cfg.accum).backward()
            running += float(loss.item())
            seen += 1
            if (micro + 1) % cfg.accum == 0:
                scaler.unscale_(opt)
                torch.nn.utils.clip_grad_norm_(
                    [p for g in params for p in g["params"]], max_norm=1.0
                )
                scaler.step(opt)
                scaler.update()
                opt.zero_grad(set_to_none=True)
                sched.step()
                step += 1
                if step % 25 == 0:
                    print(
                        f"epoch {epoch} step {step}/{total} loss {running / seen:.4f}"
                        f" {time.time() - started:.0f} s",
                        flush=True,
                    )
                if cfg.max_steps is not None and step >= cfg.max_steps:
                    break
        preds = predict(model, head, batcher, hold, cfg, device)
        rho = spearman(preds, [r["label"] for r in hold])
        history.append(
            {
                "epoch": epoch,
                "train_loss": running / max(seen, 1),
                "holdout_srocc": rho,
                "seconds": round(time.time() - started, 1),
            }
        )
        print("holdout", history[-1], flush=True)
        if rho > best or not math.isfinite(best):
            best = rho
            model.save_pretrained(out / "adapter")
            torch.save(head.state_dict(), out / "head.pt")
        torch.save(
            {
                "model": {k: v for k, v in model.state_dict().items() if "lora_" in k},
                "head": head.state_dict(),
                "opt": opt.state_dict(),
                "sched": sched.state_dict(),
                "scaler": scaler.state_dict(),
                "epoch": epoch,
                "step": step,
                "best": best,
                "history": history,
            },
            ckpt,
        )
        if cfg.max_steps is not None and step >= cfg.max_steps:
            break
    result: dict[str, Any] = {
        "config": asdict(cfg),
        "rows": {"fit": len(fit), "holdout": len(hold)},
        "history": history,
        "best_holdout_srocc": best,
        "train_seconds": round(time.time() - started, 1),
        "device": torch.cuda.get_device_name(0) if device == "cuda" else "cpu",
    }
    if predict_splits:
        from peft import set_peft_model_state_dict
        from safetensors.torch import load_file

        set_peft_model_state_dict(model, load_file(out / "adapter" / "adapter_model.safetensors"))
        head.load_state_dict(torch.load(out / "head.pt", map_location=device))
        with (out / "predictions.jsonl").open("w", encoding="utf-8") as handle:
            for split in ("val", "test"):
                subset = [r for r in rows if r["split"] == split]
                if cfg.max_steps is not None:
                    subset = subset[: cfg.batch]
                t0 = time.time()
                for r, p in zip(
                    subset, predict(model, head, batcher, subset, cfg, device), strict=True
                ):
                    handle.write(json.dumps({"id": r["id"], "split": split, "pred": p}) + "\n")
                result[f"{split}_seconds_per_video"] = round((time.time() - t0) / len(subset), 3)
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    _mlflow(cfg, result, out)
    return result


def _mlflow(cfg: Config, result: dict[str, Any], out: Path) -> None:
    """Log to a local MLflow file store when MLflow is installed; the JSON is the record."""
    try:
        import mlflow
    except ImportError:
        return
    mlflow.set_tracking_uri((out / "mlruns").resolve().as_uri())
    with mlflow.start_run(run_name=f"{cfg.model.split('/')[-1]}-r{cfg.lora_rank}-f{cfg.frames}"):
        mlflow.log_params({k: v for k, v in asdict(cfg).items() if k != "extra"})
        for h in result["history"]:
            mlflow.log_metric("holdout_srocc", h["holdout_srocc"], step=h["epoch"])
            mlflow.log_metric("train_loss", h["train_loss"], step=h["epoch"])


def probe_one(cfg: Config, data: Path, out: Path, device: str, steps: int) -> dict[str, Any]:
    """Seconds per training step and peak memory for one model and batch size."""
    import traceback

    import torch

    rows = [r for r in load_rows(data) if r["split"] == "train"]
    entry: dict[str, Any] = {"model": cfg.model, "batch": cfg.batch, "frames": cfg.frames}
    try:
        t0 = time.time()
        model, head, processor = build(cfg, device)
        entry["load_seconds"] = round(time.time() - t0, 1)
        if device == "cuda":
            entry["gb_after_load"] = round(torch.cuda.memory_allocated() / 2**30, 2)
            torch.cuda.reset_peak_memory_stats()
        entry["lora_modules"] = sum(1 for n, _m in model.named_modules() if n.endswith("lora_A"))
        entry["trainable_params"] = sum(p.numel() for p in model.parameters() if p.requires_grad)
        batcher = Batcher(processor, frames_root(data, out), cfg.frames)
        opt = torch.optim.AdamW(
            [p for p in model.parameters() if p.requires_grad] + list(head.parameters()), lr=1e-4
        )
        scaler = torch.amp.GradScaler("cuda", enabled=device == "cuda")
        times: list[float] = []
        for i in range(steps + 1):
            inputs, labels = batcher(rows[i * cfg.batch : (i + 1) * cfg.batch])
            entry["tokens_per_video"] = int(inputs["input_ids"].shape[1])
            if device == "cuda":
                torch.cuda.synchronize()
            t0 = time.time()
            with torch.autocast(device_type=device, dtype=torch.float16, enabled=device == "cuda"):
                z = forward(model, head, inputs, device)
            loss = loss_fn(z, labels, 0.2)
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            opt.zero_grad(set_to_none=True)
            if device == "cuda":
                torch.cuda.synchronize()
            if i > 0:  # the first step includes kernel warm-up
                times.append(time.time() - t0)
            entry["finite_loss"] = bool(torch.isfinite(loss))
        per_video = sum(times) / len(times) / cfg.batch
        entry["seconds_per_video_train"] = round(per_video, 3)
        fit = sum(1 for r in rows if not r["early_stop"])
        entry["minutes_per_epoch"] = round(per_video * fit / 60, 1)
        if device == "cuda":
            entry["peak_gb"] = round(torch.cuda.max_memory_allocated() / 2**30, 2)
    except Exception as exc:  # reported, so the next size can be tried
        entry["error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
        entry["where"] = traceback.format_exc().splitlines()[-12:]
        if device == "cuda":
            entry["peak_gb"] = round(torch.cuda.max_memory_allocated() / 2**30, 2)
    return entry


def probe(models: list[str], batches: list[int], data: Path, out: Path, steps: int) -> list[Any]:
    """Every model at growing batch sizes, each in a fresh process (an out-of-memory error
    leaves the GPU dirty), stopping a model at its first failure."""
    out.mkdir(parents=True, exist_ok=True)
    report: list[Any] = []
    for model in models:
        for batch in batches:
            target = out / f"probe_{model.split('/')[-1]}_b{batch}.json"
            cfg = json.dumps({"model": model, "batch": batch})
            env = {**os.environ, "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True"}
            proc = subprocess.run(
                [
                    sys.executable,
                    __file__,
                    "--mode",
                    "probe-one",
                    "--data",
                    str(data),
                    "--out",
                    str(target),
                    "--config-inline",
                    cfg,
                    "--steps",
                    str(steps),
                ],
                env=env,
                capture_output=True,
                text=True,
                timeout=3600,
            )
            if target.exists():
                entry = json.loads(target.read_text(encoding="utf-8"))
            else:
                entry = {"model": model, "batch": batch, "error": proc.stderr[-2000:]}
            report.append(entry)
            print(json.dumps(entry), flush=True)
            (out / "probe.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            if "error" in entry:
                break
    return report


def sweep(
    base: Config, grid: dict[str, list[Any]], data: Path, out: Path, *, predict_splits: bool
) -> list[dict[str, Any]]:
    """Every grid config, one per GPU at a time, each in its own process. The run to keep is
    chosen on the train holdout only; with ``predict_splits`` each run also writes val and test
    predictions so the chosen one needs no second job."""
    import torch

    gpus = max(1, torch.cuda.device_count())
    keys = list(grid)
    configs = [
        Config(**{**asdict(base), **dict(zip(keys, values, strict=True))})
        for values in itertools.product(*(grid[k] for k in keys))
    ]
    pending = list(enumerate(configs))
    running: list[tuple[int, subprocess.Popen[bytes], int]] = []
    free = list(range(gpus))
    while pending or running:
        while pending and free:
            idx, cfg = pending.pop(0)
            gpu = free.pop(0)
            run_dir = out / f"run{idx}"
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / "config.json").write_text(json.dumps(asdict(cfg)), encoding="utf-8")
            env = {
                **os.environ,
                "CUDA_VISIBLE_DEVICES": str(gpu),
                "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
            }
            log = (run_dir / "log.txt").open("wb")
            proc = subprocess.Popen(
                [
                    sys.executable,
                    __file__,
                    "--mode",
                    "train",
                    "--data",
                    str(data),
                    "--out",
                    str(run_dir),
                    "--config-json",
                    str(run_dir / "config.json"),
                    *(["--predict"] if predict_splits else []),
                ],
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            running.append((idx, proc, gpu))
            print(f"started run{idx} on GPU {gpu}: {asdict(cfg)}", flush=True)
        time.sleep(20)
        for item in running[:]:
            idx, proc, gpu = item
            if proc.poll() is not None:
                running.remove(item)
                free.append(gpu)
                print(f"run{idx} finished with code {proc.returncode}", flush=True)
    results = []
    for idx, _cfg in enumerate(configs):
        path = out / f"run{idx}" / "result.json"
        if path.exists():
            results.append(json.loads(path.read_text(encoding="utf-8")))
        else:
            log = (out / f"run{idx}" / "log.txt").read_text(encoding="utf-8", errors="replace")
            results.append({"config": asdict(configs[idx]), "error": log[-3000:]})
    (out / "sweep.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["probe", "probe-one", "train", "sweep"], default=None)
    parser.add_argument("--config-inline", default=None, help="JSON config overrides")
    parser.add_argument("--steps", type=int, default=3)
    parser.add_argument("--data", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--config-json", type=Path, default=None)
    parser.add_argument("--smoke", action="store_true", help="a few steps, a code check")
    parser.add_argument(
        "--predict", action="store_true", help="also write val and test predictions"
    )
    args = parser.parse_args()
    job = dict(KAGGLE_JOB) if args.mode is None else {}
    _ensure_packages()
    import torch

    device = "cuda" if torch.cuda.is_available() else "cpu"
    default_data, default_out = _default_paths()
    data = args.data or default_data
    out = args.out or default_out
    mode = args.mode or job.get("mode", "train")
    overrides: dict[str, Any] = dict(job.get("config", {}))
    if args.config_json is not None:
        overrides.update(json.loads(args.config_json.read_text(encoding="utf-8")))
    if args.config_inline:
        overrides.update(json.loads(args.config_inline))
    if args.model:
        overrides["model"] = args.model
    if args.smoke or job.get("smoke"):
        overrides.update({"max_steps": 2, "batch": 2, "accum": 1, "epochs": 1, "frames": 4})
    cfg = Config(**overrides)
    print(f"mode {mode} on {device}, data {data}, out {out}", flush=True)
    if mode == "probe":
        probe(
            job.get("models", [cfg.model]),
            job.get("batches", [1, 2, 4]),
            data,
            out,
            int(job.get("steps", 3)),
        )
    elif mode == "probe-one":
        entry = probe_one(cfg, data, out.parent, device, args.steps)
        out.write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")
    elif mode == "sweep":
        sweep(cfg, job["grid"], data, out, predict_splits=bool(job.get("predict")))
    else:
        train(
            cfg, data, out, predict_splits=args.predict or bool(job.get("predict")), device=device
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
