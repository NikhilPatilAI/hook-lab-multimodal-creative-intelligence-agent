"""Measure the M4 path over real HTTP: sign up, upload, live progress, report, re-upload.

Needs a running API (``make dev``) and worker (``make worker``) on the same Postgres. Writes
``evals/results/api_roundtrip.json`` and ``.md``. Uses only the standard library as the client.

    uv run python scripts/api_roundtrip.py tests/fixtures/generated/hindi_text.mp4
"""

from __future__ import annotations

import argparse
import json
import platform
import secrets
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

OUT = Path("evals/results")


def call(
    base: str,
    method: str,
    path: str,
    *,
    body: bytes | None = None,
    token: str | None = None,
    content_type: str = "application/json",
) -> Any:
    request = urllib.request.Request(base + path, data=body, method=method)  # noqa: S310
    request.add_header("Content-Type", content_type)
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
        return json.loads(response.read() or b"null")


def follow(base: str, job_id: str, token: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Read the SSE stream to the end; returns stage events (with arrival times) and done."""
    request = urllib.request.Request(base + f"/v1/jobs/{job_id}/events")  # noqa: S310
    request.add_header("Authorization", f"Bearer {token}")
    stages: list[dict[str, Any]] = []
    done: dict[str, Any] = {}
    event = ""
    start = time.perf_counter()
    with urllib.request.urlopen(request, timeout=900) as response:  # noqa: S310
        for raw in response:
            line = raw.decode("utf-8").rstrip("\r\n")
            if line.startswith("event:"):
                event = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data = json.loads(line.split(":", 1)[1])
                if event == "stage":
                    data["arrived_s"] = round(time.perf_counter() - start, 2)
                    stages.append(data)
                elif event == "done":
                    done = data
                    break
    return stages, done


def run_once(base: str, token: str, video: Path, name: str) -> dict[str, Any]:
    started = time.perf_counter()
    upload = call(
        base,
        "POST",
        f"/v1/videos?filename={urllib.request.quote(name)}",
        body=video.read_bytes(),
        token=token,
        content_type="application/octet-stream",
    )
    accepted = time.perf_counter() - started
    stages, done = follow(base, upload["job_id"], token)
    total = time.perf_counter() - started
    report = call(base, "GET", f"/v1/reports/{done['report_id']}", token=token)
    timeline = report["timeline"]
    return {
        "job_id": upload["job_id"],
        "reused_video": upload["reused_video"],
        "status": done["status"],
        "upload_accepted_s": round(accepted, 2),
        "report_ready_s": round(total, 2),
        "events": [f"{s['stage']}:{s['status']}" for s in stages],
        "cached_stages": sorted(s["name"] for s in timeline["stages"] if s["cached"]),
        "score_status": report["score"]["status"],
        "evidence": len(timeline["evidence"]),
        "transcript": (timeline["transcript"] or {}).get("text", ""),
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path)
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    base = args.base.rstrip("/")
    try:
        ready = call(base, "GET", "/readyz")
    except urllib.error.URLError as exc:
        raise SystemExit(f"API not reachable at {base}: {exc}") from exc
    email = f"roundtrip-{secrets.token_hex(4)}@example.com"
    signup = call(
        base,
        "POST",
        "/v1/auth/signup",
        body=json.dumps({"email": email, "password": secrets.token_urlsafe(16)}).encode(),
    )
    token = signup["token"]
    first = run_once(base, token, args.video, args.video.name)
    second = run_once(base, token, args.video, "re-upload " + args.video.name)
    result = {
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "machine": f"{platform.system()} {platform.machine()}",
        "video": args.video.name,
        "video_bytes": args.video.stat().st_size,
        "readyz": ready,
        "first_upload": first,
        "re_upload": second,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "api_roundtrip.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    lines = [
        "# API round trip (M4)",
        "",
        f"Measured {result['measured_at'][:10]} on {result['machine']}, CPU only, real engines,",
        "API (uvicorn) and one worker on the same laptop, Postgres 16 in WSL.",
        f"Video: `{args.video.name}` ({result['video_bytes']} bytes).",
        "",
        "| Run | Upload accepted s | Report ready s | Cached stages | Score |",
        "|---|---|---|---|---|",
    ]
    for label, run in (("First upload", first), ("Re-upload", second)):
        lines.append(
            f"| {label} | {run['upload_accepted_s']} | {run['report_ready_s']} | "
            f"{', '.join(run['cached_stages']) or 'none'} | {run['score_status']} |"
        )
    lines += [
        "",
        "Report ready is measured from the start of the upload to the SSE `done` event.",
        "The score is `unavailable` until M3 trains a model (no number is shown before then).",
    ]
    (OUT / "api_roundtrip.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
