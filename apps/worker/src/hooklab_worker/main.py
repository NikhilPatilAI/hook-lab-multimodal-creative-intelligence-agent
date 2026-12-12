"""``hooklab-worker``: pull analysis jobs from the Postgres queue until stopped.

One job at a time per process (perception already uses every core). Engines load once at start.
A heartbeat thread keeps the job's lock alive; a job whose worker dies is requeued by the reaper
that every worker runs. Ctrl+C or SIGTERM finishes the current job, then exits; a second Ctrl+C
aborts it (the reaper requeues it later).
"""

from __future__ import annotations

import argparse
import logging
import os
import signal
import socket
import sys
import threading
import time
import uuid
from types import FrameType

from hooklab_core.config import Settings, get_settings
from hooklab_core.db.engine import make_engine
from hooklab_core.db.migrate import upgrade
from hooklab_core.jobs import AnalysisRunner, PermanentJobError
from hooklab_core.perception.pipeline import build_engines
from hooklab_core.queue import Queue
from hooklab_core.retrieval.embed import LazyEmbedder
from hooklab_core.scoring import load_scorer
from hooklab_core.storage import LocalStorage

log = logging.getLogger("hooklab.worker")


class Worker:
    def __init__(
        self,
        runner: AnalysisRunner,
        *,
        worker_id: str,
        poll_s: float = 1.0,
        heartbeat_s: float = 15.0,
        stale_after_s: float = 120.0,
        reap_every_s: float = 30.0,
    ) -> None:
        self.runner = runner
        self.queue = runner.queue
        self.worker_id = worker_id
        self.poll_s = poll_s
        self.heartbeat_s = heartbeat_s
        self.stale_after_s = stale_after_s
        self.reap_every_s = reap_every_s
        self.stop = threading.Event()
        self._next_reap = 0.0

    def _maybe_reap(self) -> None:
        now = time.monotonic()
        if now < self._next_reap:
            return
        self._next_reap = now + self.reap_every_s
        if reaped := self.queue.reap(self.stale_after_s):
            log.warning("requeued %d job(s) whose worker stopped sending heartbeats", reaped)

    def _beat(self, job_id: uuid.UUID, done: threading.Event) -> None:
        while not done.wait(self.heartbeat_s):
            if not self.queue.heartbeat(job_id, self.worker_id):
                log.warning("job %s: lost the lock; its result will be discarded", job_id)
                return

    def run_once(self) -> bool:
        """Process one job if one is due. Returns False when the queue had nothing to do."""
        self._maybe_reap()
        job = self.queue.claim(self.worker_id)
        if job is None:
            return False
        log.info("job %s: started (attempt %d of %d)", job.id, job.attempts, job.max_attempts)
        started = time.perf_counter()
        done = threading.Event()
        beat = threading.Thread(target=self._beat, args=(job.id, done), daemon=True)
        beat.start()

        def stop_beat() -> None:
            # Stop heartbeats before the final write, so a beat that lands after the job left
            # "running" is never reported as a lost lock. The final write still checks the lock.
            done.set()
            beat.join(timeout=5)

        try:
            save = self.runner.process(job)
        except PermanentJobError as exc:
            stop_beat()
            self.queue.fail(job.id, self.worker_id, str(exc), retryable=False)
            log.warning("job %s: failed, not retrying: %s", job.id, exc)
        except Exception as exc:
            stop_beat()
            status = self.queue.fail(
                job.id, self.worker_id, f"{type(exc).__name__}: {exc}", retryable=True
            )
            log.exception("job %s: error, now %s", job.id, status)
        else:
            stop_beat()
            saved = self.queue.succeed_with(job.id, self.worker_id, save)
            if saved is None:
                log.warning("job %s: finished after losing the lock; result discarded", job.id)
            else:
                log.info(
                    "job %s (%s): saved %s in %.1f s",
                    job.id,
                    job.kind,
                    saved,
                    time.perf_counter() - started,
                )
        finally:
            stop_beat()
        return True

    def run_forever(self) -> None:
        while not self.stop.is_set():
            try:
                worked = self.run_once()
            except Exception:
                log.exception("queue unavailable; retrying in %.0f s", max(self.poll_s, 5.0))
                self.stop.wait(max(self.poll_s, 5.0))
                continue
            if not worked:
                self.stop.wait(self.poll_s)


def build_worker(settings: Settings) -> Worker:
    if settings.database_url is None:
        raise SystemExit("HOOKLAB_DATABASE_URL is not set: the worker needs Postgres.")
    engine = make_engine(settings.database_url.get_secret_value())
    if settings.auto_migrate:
        upgrade(engine)
    queue = Queue(
        engine,
        max_attempts=settings.job_max_attempts,
        backoff_base_s=settings.job_backoff_base_s,
        backoff_cap_s=settings.job_backoff_cap_s,
    )
    runner = AnalysisRunner(
        engine=engine,
        storage=LocalStorage(settings.storage_dir),
        settings=settings,
        engines=build_engines(settings),
        scorer=load_scorer(settings),
        queue=queue,
        embedder=LazyEmbedder(settings).get,
    )
    for note in runner.engines.notes:
        log.warning("%s", note)
    return Worker(
        runner,
        worker_id=f"{socket.gethostname()}:{os.getpid()}",
        poll_s=settings.worker_poll_s,
        heartbeat_s=settings.worker_heartbeat_s,
        stale_after_s=settings.job_stale_after_s,
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="hooklab-worker", description=__doc__)
    parser.add_argument("--drain", action="store_true", help="Exit once the queue has no due jobs.")
    args = parser.parse_args(argv)
    settings = get_settings()
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        stream=sys.stderr,
    )
    worker = build_worker(settings)

    def on_signal(signum: int, _frame: FrameType | None) -> None:
        if worker.stop.is_set():
            raise KeyboardInterrupt
        log.info("stopping after the current job (signal %d again to abort it)", signum)
        worker.stop.set()

    signal.signal(signal.SIGINT, on_signal)
    signal.signal(signal.SIGTERM, on_signal)
    log.info("worker %s ready", worker.worker_id)
    if args.drain:
        while not worker.stop.is_set() and worker.run_once():
            pass
        return
    worker.run_forever()


if __name__ == "__main__":
    main()
