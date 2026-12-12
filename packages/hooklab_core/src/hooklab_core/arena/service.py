"""Hook Arena polls (F7): made from a finished Hook Surgeon or Script Doctor run, voted on
blind through a public link, read back as Bradley-Terry chances with rater agreement.

* A poll's link token is 192 random bits stored only as SHA-256, like share links.
* The public view carries item kinds and texts (for script polls) only: never labels, scores,
  roles or which item is the edit. Item 0 is always the original; voters cannot tell.
* Voters are anonymous: the web app keeps a random cookie; only its hash with the poll id is
  stored. A voter sees each pair once.
"""

from __future__ import annotations

import hashlib
import math
import re
import secrets
import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Literal

from sqlalchemy import Engine, func, insert, select, update
from sqlalchemy.exc import IntegrityError

from hooklab_core.arena.stats import (
    BeatRow,
    Vote,
    beat_original,
    bradley_terry,
    pair_agreement,
    votes_needed,
)
from hooklab_core.db.tables import arena_polls, arena_votes, script_runs, surgeon_runs, voice_tests

MAX_CHALLENGERS: Final = 3
TOKEN_BYTES: Final = 24
DPO_PROMPT: Final = "Rewrite the opening line of a short video: "
_Z95: Final = 1.959963984540054

Kind = Literal["surgeon", "script"]


class VoteError(ValueError):
    """The vote cannot be taken: unknown or closed poll, a pair outside it, or a repeat."""


@dataclass(frozen=True, slots=True)
class Item:
    role: Literal["original", "variant", "rewrite"]
    label: str
    text: str | None = None
    file: str | None = None
    proven: bool = False
    model_score: float | None = None

    def to_json(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "label": self.label,
            "text": self.text,
            "file": self.file,
            "proven": self.proven,
            "model_score": self.model_score,
        }

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> Item:
        return cls(
            role=data["role"],
            label=data["label"],
            text=data.get("text"),
            file=data.get("file"),
            proven=bool(data.get("proven")),
            model_score=data.get("model_score"),
        )


@dataclass(frozen=True, slots=True)
class Poll:
    id: uuid.UUID
    kind: Kind
    title: str
    items: list[Item]
    source_id: uuid.UUID
    created_at: datetime
    closed_at: datetime | None
    votes: int = 0
    voters: int = 0


@dataclass(frozen=True, slots=True)
class PublicItem:
    index: int
    kind: Literal["video", "text"]
    text: str | None


@dataclass(frozen=True, slots=True)
class PublicPoll:
    kind: Kind
    items: list[PublicItem]
    open: bool


@dataclass(frozen=True, slots=True)
class Results:
    poll: Poll
    strengths: list[float]
    beat_original: list[BeatRow]
    votes: int
    skips: int
    voters: int
    alpha: float | None
    alpha_units: int
    votes_needed_60_40: int = field(default_factory=lambda: votes_needed(0.6))


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def voter_hash(poll_id: uuid.UUID, voter: str) -> str:
    return hashlib.sha256(f"{poll_id}:{voter}".encode()).hexdigest()


def wilson(successes: int, n: int) -> tuple[float | None, float | None]:
    """Wilson score 95% interval for a share."""
    if n <= 0:
        return None, None
    p = successes / n
    z2 = _Z95 * _Z95
    centre = (p + z2 / (2 * n)) / (1 + z2 / n)
    spread = _Z95 * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return max(0.0, centre - spread), min(1.0, centre + spread)


# Creating polls.


def _surgeon_items(result: dict[str, Any]) -> list[Item]:
    original = result.get("original") or {}
    if result.get("status") != "ok" or not original.get("file"):
        raise ValueError("The Hook Surgeon run has not finished with a playable original.")
    usable = [v for v in result.get("variants") or [] if v.get("file") and not v.get("error")]
    recommended = result.get("recommended")
    usable.sort(
        key=lambda v: (
            not v.get("proven"),
            v.get("id") != recommended,
            -(v.get("score") if v.get("score") is not None else -math.inf),
        )
    )
    items = [
        Item("original", "Original", file=str(original["file"]), model_score=original.get("score"))
    ]
    for v in usable[:MAX_CHALLENGERS]:
        items.append(
            Item(
                "variant",
                " + ".join(v.get("labels") or [str(v["id"])]),
                file=str(v["file"]),
                proven=bool(v.get("proven")),
                model_score=v.get("score"),
            )
        )
    if len(items) < 2:
        raise ValueError("The Hook Surgeon run has no playable variant to compare.")
    return items


def _script_items(result: dict[str, Any]) -> list[Item]:
    hook = str(result.get("hook") or "").strip()
    if not hook:
        raise ValueError("The Script Doctor run has not finished.")
    rewrites = [r for r in result.get("rewrites") or [] if str(r.get("text") or "").strip()]
    rewrites.sort(key=lambda r: not r.get("beats_original"))  # stable: keeps the ranking
    items = [Item("original", "Original", text=hook)]
    seen = {hook}
    for r in rewrites:
        text = str(r["text"]).strip()
        if text in seen:
            continue
        seen.add(text)
        items.append(
            Item(
                "rewrite", f"Rewrite {len(items)}", text=text, proven=bool(r.get("beats_original"))
            )
        )
        if len(items) > MAX_CHALLENGERS:
            break
    if len(items) < 2:
        raise ValueError("The Script Doctor run has no rewrite to compare.")
    return items


def _insert(
    engine: Engine, ws: uuid.UUID, kind: Kind, source: uuid.UUID, title: str, items: list[Item]
) -> tuple[str, Poll]:
    token = secrets.token_urlsafe(TOKEN_BYTES)
    column = "surgeon_run_id" if kind == "surgeon" else "script_run_id"
    with engine.begin() as conn:
        row = conn.execute(
            insert(arena_polls)
            .values(
                workspace_id=ws,
                token_hash=hash_token(token),
                kind=kind,
                title=title,
                items=[i.to_json() for i in items],
                **{column: source},
            )
            .returning(arena_polls.c.id, arena_polls.c.created_at)
        ).one()
    return token, Poll(row.id, kind, title, items, source, row.created_at, None)


def create_from_surgeon(
    engine: Engine, ws: uuid.UUID, run_id: uuid.UUID, *, title: str | None = None
) -> tuple[str, Poll]:
    with engine.connect() as conn:
        row = conn.execute(
            select(surgeon_runs.c.result, surgeon_runs.c.created_at).where(
                surgeon_runs.c.id == run_id, surgeon_runs.c.workspace_id == ws
            )
        ).first()
    if row is None:
        raise LookupError("No such Hook Surgeon run.")
    if row.result is None:
        raise ValueError("The Hook Surgeon run has not finished yet.")
    items = _surgeon_items(row.result)
    return _insert(engine, ws, "surgeon", run_id, title or "Hook Surgeon openings", items)


def create_from_script(
    engine: Engine, ws: uuid.UUID, run_id: uuid.UUID, *, title: str | None = None
) -> tuple[str, Poll]:
    with engine.connect() as conn:
        row = conn.execute(
            select(script_runs.c.result).where(
                script_runs.c.id == run_id, script_runs.c.workspace_id == ws
            )
        ).first()
    if row is None:
        raise LookupError("No such Script Doctor run.")
    items = _script_items(row.result or {})
    return _insert(engine, ws, "script", run_id, title or "Script Doctor hooks", items)


# Reading polls (owner).


def _poll(row: Any, votes: int = 0, voters: int = 0) -> Poll:
    return Poll(
        id=row.id,
        kind=row.kind,
        title=row.title,
        items=[Item.from_json(i) for i in row.items],
        source_id=row.surgeon_run_id or row.script_run_id,
        created_at=row.created_at,
        closed_at=row.closed_at,
        votes=votes,
        voters=voters,
    )


def list_polls(engine: Engine, ws: uuid.UUID) -> list[Poll]:
    counts = (
        select(
            arena_votes.c.poll_id,
            func.count().filter(arena_votes.c.winner.is_not(None)).label("votes"),
            func.count(func.distinct(arena_votes.c.voter_hash)).label("voters"),
        )
        .group_by(arena_votes.c.poll_id)
        .subquery()
    )
    with engine.connect() as conn:
        rows = conn.execute(
            select(arena_polls, counts.c.votes, counts.c.voters)
            .outerjoin(counts, counts.c.poll_id == arena_polls.c.id)
            .where(arena_polls.c.workspace_id == ws)
            .order_by(arena_polls.c.created_at.desc())
        ).all()
    return [_poll(r, int(r.votes or 0), int(r.voters or 0)) for r in rows]


def get_poll(engine: Engine, ws: uuid.UUID, poll_id: uuid.UUID) -> Poll | None:
    with engine.connect() as conn:
        row = conn.execute(
            select(arena_polls).where(arena_polls.c.id == poll_id, arena_polls.c.workspace_id == ws)
        ).first()
    return None if row is None else _poll(row)


def close_poll(engine: Engine, ws: uuid.UUID, poll_id: uuid.UUID) -> bool:
    with engine.begin() as conn:
        done = conn.execute(
            update(arena_polls)
            .where(
                arena_polls.c.id == poll_id,
                arena_polls.c.workspace_id == ws,
                arena_polls.c.closed_at.is_(None),
            )
            .values(closed_at=func.now())
            .returning(arena_polls.c.id)
        ).first()
        if done is not None:
            return True
        exists = conn.execute(
            select(arena_polls.c.id).where(
                arena_polls.c.id == poll_id, arena_polls.c.workspace_id == ws
            )
        ).first()
    return exists is not None


def _votes(engine: Engine, poll_id: uuid.UUID) -> tuple[list[Vote], int, int]:
    with engine.connect() as conn:
        rows = conn.execute(
            select(
                arena_votes.c.voter_hash,
                arena_votes.c.left_item,
                arena_votes.c.right_item,
                arena_votes.c.winner,
            ).where(arena_votes.c.poll_id == poll_id)
        ).all()
    votes = [
        Vote(r.voter_hash, r.left_item, r.right_item, r.winner)
        for r in rows
        if r.winner is not None
    ]
    skips = sum(1 for r in rows if r.winner is None)
    return votes, skips, len({r.voter_hash for r in rows})


def results(
    engine: Engine, ws: uuid.UUID, poll_id: uuid.UUID, *, resamples: int = 1000
) -> Results | None:
    poll = get_poll(engine, ws, poll_id)
    if poll is None:
        return None
    votes, skips, voters = _votes(engine, poll_id)
    n = len(poll.items)
    alpha, units = pair_agreement(votes)
    return Results(
        poll=poll,
        strengths=bradley_terry(n, votes),
        beat_original=beat_original(n, votes, original=0, resamples=resamples, seed=0),
        votes=len(votes),
        skips=skips,
        voters=voters,
        alpha=alpha,
        alpha_units=units,
    )


# The public side.


def _open_poll(engine: Engine, token: str) -> Any:
    with engine.connect() as conn:
        return conn.execute(
            select(arena_polls).where(arena_polls.c.token_hash == hash_token(token))
        ).first()


def public_poll(engine: Engine, token: str) -> PublicPoll | None:
    row = _open_poll(engine, token)
    if row is None:
        return None
    kind: Kind = row.kind
    items = [
        PublicItem(
            i,
            "video" if kind == "surgeon" else "text",
            None if kind == "surgeon" else it.get("text"),
        )
        for i, it in enumerate(row.items)
    ]
    return PublicPoll(kind, items, row.closed_at is None)


_MEDIA_STEM = re.compile(r"^(original|v\d{1,3})$")


def public_media(engine: Engine, token: str, index: int) -> tuple[uuid.UUID, str] | None:
    """(Hook Surgeon run id, proxy file name) for a video item of an open poll."""
    row = _open_poll(engine, token)
    if row is None or row.kind != "surgeon" or row.closed_at is not None:
        return None
    if not 0 <= index < len(row.items):
        return None
    name = row.items[index].get("file")
    if not isinstance(name, str):
        return None
    # Hook Surgeon records proxies as "original.mp4" and "v3.mp4"; accept a bare stem as well.
    stem = name.removesuffix(".mp4")
    if not _MEDIA_STEM.match(stem):
        return None
    return row.surgeon_run_id, f"{stem}.mp4"


def next_pair(engine: Engine, token: str, voter: str) -> tuple[int, int] | None:
    """The least-voted pair this voter has not seen, in random order; None when done."""
    row = _open_poll(engine, token)
    if row is None or row.closed_at is not None:
        return None
    n = len(row.items)
    who = voter_hash(row.id, voter)
    with engine.connect() as conn:
        rows = conn.execute(
            select(arena_votes.c.pair_lo, arena_votes.c.pair_hi, arena_votes.c.voter_hash).where(
                arena_votes.c.poll_id == row.id
            )
        ).all()
    seen = {(r.pair_lo, r.pair_hi) for r in rows if r.voter_hash == who}
    load: dict[tuple[int, int], int] = defaultdict(int)
    for r in rows:
        load[(r.pair_lo, r.pair_hi)] += 1
    open_pairs = [(a, b) for a in range(n) for b in range(a + 1, n) if (a, b) not in seen]
    if not open_pairs:
        return None
    least = min(load[p] for p in open_pairs)
    candidates = [p for p in open_pairs if load[p] == least]
    a, b = candidates[secrets.randbelow(len(candidates))]
    return (a, b) if secrets.randbelow(2) else (b, a)


def vote(engine: Engine, token: str, voter: str, left: int, right: int, winner: int | None) -> None:
    row = _open_poll(engine, token)
    if row is None:
        raise VoteError("No such poll.")
    if row.closed_at is not None:
        raise VoteError("This poll is closed.")
    n = len(row.items)
    if not (0 <= left < n and 0 <= right < n) or left == right:
        raise VoteError("That pair is not in this poll.")
    if winner is not None and winner not in (left, right):
        raise VoteError("The winner must be one of the pair.")
    try:
        with engine.begin() as conn:
            conn.execute(
                insert(arena_votes).values(
                    poll_id=row.id,
                    voter_hash=voter_hash(row.id, voter),
                    left_item=left,
                    right_item=right,
                    pair_lo=min(left, right),
                    pair_hi=max(left, right),
                    winner=winner,
                )
            )
    except IntegrityError as exc:
        raise VoteError("You have already voted on this pair.") from exc


# Exports and the Goodhart check.


def _majority_pairs(items: Sequence[dict[str, Any]], votes: Sequence[Vote]) -> list[dict[str, Any]]:
    tally: dict[tuple[int, int], list[int]] = defaultdict(lambda: [0, 0])
    for v in votes:
        lo, hi = min(v.left, v.right), max(v.left, v.right)
        tally[(lo, hi)][0 if v.winner == lo else 1] += 1
    pairs: list[dict[str, Any]] = []
    original = str(items[0].get("text") or "")
    for (lo, hi), (lo_wins, hi_wins) in sorted(tally.items()):
        if lo_wins == hi_wins:
            continue
        chosen, rejected = (lo, hi) if lo_wins > hi_wins else (hi, lo)
        pairs.append(
            {
                "prompt": DPO_PROMPT + original,
                "chosen": str(items[chosen].get("text") or ""),
                "rejected": str(items[rejected].get("text") or ""),
                "votes": f"{max(lo_wins, hi_wins)}-{min(lo_wins, hi_wins)}",
                "source": "arena",
            }
        )
    return pairs


def preferences(engine: Engine, ws: uuid.UUID) -> list[dict[str, Any]]:
    """Text preference pairs for DPO: script polls by majority, then answered voice tests."""
    with engine.connect() as conn:
        polls = conn.execute(
            select(arena_polls.c.id, arena_polls.c["items"])
            .where(arena_polls.c.workspace_id == ws, arena_polls.c.kind == "script")
            .order_by(arena_polls.c.created_at)
        ).all()
        tests = conn.execute(
            select(voice_tests.c.options, voice_tests.c.choice, script_runs.c.result)
            .join(script_runs, script_runs.c.id == voice_tests.c.run_id)
            .where(voice_tests.c.workspace_id == ws, voice_tests.c.choice.is_not(None))
            .order_by(voice_tests.c.created_at)
        ).all()
    out: list[dict[str, Any]] = []
    for poll in polls:
        votes, _, _ = _votes(engine, poll.id)
        out.extend(_majority_pairs(poll.items, votes))
    for t in tests:
        options = list(t.options)
        out.append(
            {
                "prompt": DPO_PROMPT + str((t.result or {}).get("hook") or ""),
                "chosen": options[t.choice],
                "rejected": options[1 - t.choice],
                "votes": "1-0",
                "source": "voice_test",
            }
        )
    return out


def goodhart_summary(engine: Engine) -> dict[str, Any]:
    """Across every workspace (aggregates only): do people prefer edits the model proved, and do
    creators pick the voiced rewrite in blind tests?"""
    with engine.connect() as conn:
        polls = conn.execute(
            select(arena_polls.c.id, arena_polls.c["items"]).where(arena_polls.c.kind == "surgeon")
        ).all()
        voice = conn.execute(
            select(
                func.count(),
                func.count().filter(voice_tests.c.choice == voice_tests.c.voiced_index),
            ).where(voice_tests.c.choice.is_not(None))
        ).one()
    preferred = total = with_votes = 0
    for poll in polls:
        proven = {i for i, item in enumerate(poll.items) if item.get("proven") and i != 0}
        votes, _, _ = _votes(engine, poll.id)
        direct = [v for v in votes if {v.left, v.right} & proven and 0 in (v.left, v.right)]
        if direct:
            with_votes += 1
        total += len(direct)
        preferred += sum(1 for v in direct if v.winner != 0)
    low, high = wilson(preferred, total)
    answered, voiced = int(voice[0]), int(voice[1])
    vlow, vhigh = wilson(voiced, answered)
    return {
        "proven_edit": {
            "polls": with_votes,
            "votes": total,
            "preferred": preferred,
            "share": preferred / total if total else None,
            "ci_low": low,
            "ci_high": high,
        },
        "voice_tests": {
            "answered": answered,
            "voiced_picked": voiced,
            "share": voiced / answered if answered else None,
            "ci_low": vlow,
            "ci_high": vhigh,
        },
    }
