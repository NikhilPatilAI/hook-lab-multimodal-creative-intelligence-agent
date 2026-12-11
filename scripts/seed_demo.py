"""Seed the demo: a demo account with sample reports, then print where to log in.

Runs in the seed container of ``make demo`` (infra/docker/python.Dockerfile, target ``seed``) and
talks to the API over HTTP like any client. Safe to run again: it reuses the account, the rendered
videos and the reports it already made.

The sample videos are synthetic (FFmpeg plus offline Piper TTS, ``hooklab fixtures``); no real
person's video is ever used. The demo password is generated on the first run and kept in the seed
volume, so it is shown only on this machine's console, never written to the repository.
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

API = os.environ.get("HOOKLAB_API_URL", "http://api:8000").rstrip("/")
WEB = os.environ.get("HOOKLAB_DEMO_WEB_URL", "http://localhost:3000").rstrip("/")
STATE = Path(os.environ.get("HOOKLAB_SEED_DIR", "/seed"))
EMAIL = os.environ.get("HOOKLAB_DEMO_EMAIL", "demo@hooklab.test")
SAMPLES = ("strong_start.mp4", "slow_start.mp4", "static_slide.mp4")
READY_TIMEOUT_S = 300.0
# The first run downloads the pinned speech, OCR, face and embedding models before analysing.
JOB_TIMEOUT_S = float(os.environ.get("HOOKLAB_SEED_JOB_TIMEOUT_S", "1800"))
FIXTURES_TIMEOUT_S = 900.0


class ApiError(RuntimeError):
    def __init__(self, status: int, body: str) -> None:
        super().__init__(f"HTTP {status}: {body[:300]}")
        self.status = status


def call(
    method: str,
    path: str,
    *,
    token: str | None = None,
    body: dict[str, Any] | None = None,
    data: bytes | None = None,
    content_type: str | None = None,
    timeout_s: float = 60.0,
) -> Any:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    payload = data
    if body is not None:
        payload = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    elif content_type:
        headers["Content-Type"] = content_type
    url = path if path.startswith("http") else f"{API}{path}"
    if not url.startswith(("http://", "https://")):
        raise ValueError(f"not an HTTP URL: {url}")
    request = urllib.request.Request(url, data=payload, headers=headers, method=method)  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:  # noqa: S310
            raw = response.read()
    except urllib.error.HTTPError as exc:
        raise ApiError(exc.code, exc.read().decode(errors="replace")) from exc
    return json.loads(raw) if raw else None


def wait_until_ready() -> None:
    deadline = time.monotonic() + READY_TIMEOUT_S
    while True:
        try:
            call("GET", "/readyz", timeout_s=5.0)
            return
        except (OSError, ApiError) as exc:
            if time.monotonic() > deadline:
                raise SystemExit(
                    f"the API at {API} was not ready after {READY_TIMEOUT_S:.0f} s: {exc}"
                ) from exc
            time.sleep(2.0)


def demo_password() -> str:
    from_env = os.environ.get("HOOKLAB_DEMO_PASSWORD")
    if from_env:
        return from_env
    saved = STATE / "demo_password.txt"
    if saved.exists():
        return saved.read_text(encoding="utf-8").strip()
    password = secrets.token_urlsafe(12)
    STATE.mkdir(parents=True, exist_ok=True)
    saved.write_text(password + "\n", encoding="utf-8")
    saved.chmod(0o600)
    return password


def sign_in(password: str) -> str:
    try:
        created = call(
            "POST",
            "/v1/auth/signup",
            body={"email": EMAIL, "password": password, "workspace_name": "Demo"},
        )
        return str(created["token"])
    except ApiError as exc:
        if exc.status != 409:
            raise
    try:
        return str(
            call("POST", "/v1/auth/login", body={"email": EMAIL, "password": password})["token"]
        )
    except ApiError as exc:
        raise SystemExit(
            f"{EMAIL} already exists with a different password. Set HOOKLAB_DEMO_PASSWORD, or "
            "reset the demo with `make demo-reset`."
        ) from exc


def render_samples() -> Path:
    out = STATE / "fixtures"
    if all((out / name).exists() for name in SAMPLES):
        return out
    print("Rendering the synthetic sample videos (FFmpeg and offline TTS)...", flush=True)
    hooklab = shutil.which("hooklab")
    if hooklab is None:
        raise SystemExit("the hooklab command is missing from this image")
    subprocess.run(
        [hooklab, "fixtures", "--out", str(out)],
        check=True,
        timeout=FIXTURES_TIMEOUT_S,
    )
    return out


def analyse(token: str, video: Path) -> dict[str, Any]:
    upload = call(
        "POST",
        f"/v1/videos?filename={video.name}",
        token=token,
        data=video.read_bytes(),
        content_type="video/mp4",
        timeout_s=300.0,
    )
    deadline = time.monotonic() + JOB_TIMEOUT_S
    while True:
        job: dict[str, Any] = call("GET", upload["job_url"], token=token)
        if job["status"] in ("succeeded", "failed", "dead"):
            return job
        if time.monotonic() > deadline:
            raise SystemExit(f"{video.name} was still {job['status']} after {JOB_TIMEOUT_S:.0f} s")
        time.sleep(3.0)


def main() -> int:
    wait_until_ready()
    password = demo_password()
    token = sign_in(password)
    samples = render_samples()
    print(
        "Analysing the sample videos (the first run also downloads the local models)...", flush=True
    )
    for name in SAMPLES:
        started = time.monotonic()
        job = analyse(token, samples / name)
        took = time.monotonic() - started
        if job["status"] != "succeeded":
            print(f"  {name}: {job['status']} ({job.get('error')})", flush=True)
            continue
        envelope = call("GET", f"/v1/reports/{job['report_id']}", token=token)
        score = envelope["report"]["score"]
        rank = score.get("percentile")
        shown = f"Hook Rank {rank:.1f}" if isinstance(rank, int | float) else "score unavailable"
        print(f"  {name}: {shown} ({took:.0f} s)  {WEB}/reports/{job['report_id']}", flush=True)
    print(
        "\nHook Lab is running.\n"
        f"  Open      {WEB}\n"
        f"  Log in    {EMAIL}\n"
        f"  Password  {password}\n"
        "  (kept in the seed volume; `make demo-down` stops the demo, `make demo-reset` wipes it)",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
