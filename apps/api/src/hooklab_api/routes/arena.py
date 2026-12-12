"""Hook Arena (F7): the owner makes polls from Hook Surgeon or Script Doctor runs and reads the
results; anyone with the link votes blind (no sign in, rate limited per IP)."""

from __future__ import annotations

import json
import re
import uuid
from typing import Annotated, Final

from fastapi import APIRouter, Header, HTTPException, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from hooklab_api.limits import enforce, request_ip
from hooklab_api.schemas import (
    BeatOut,
    PairOut,
    PollCreatedOut,
    PollIn,
    PollItemOut,
    PollOut,
    PollResultsOut,
    PublicPollItemOut,
    PublicPollOut,
    VoteIn,
)
from hooklab_api.security import PrincipalDep
from hooklab_api.state import DbDep
from hooklab_core.arena import service as arena
from hooklab_core.arena.stats import MIN_VOTERS
from hooklab_core.storage import StorageError
from hooklab_core.surgeon import store as surgeon_store

router = APIRouter(tags=["arena"])

_VOTER: Final = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
VoterHeader = Annotated[str, Header(alias="X-Hooklab-Voter")]


def _poll(p: arena.Poll) -> PollOut:
    return PollOut(
        id=p.id,
        kind=p.kind,
        title=p.title,
        source_id=p.source_id,
        items=[
            PollItemOut(
                index=i,
                role=it.role,
                label=it.label,
                text=it.text,
                proven=it.proven,
                model_score=it.model_score,
            )
            for i, it in enumerate(p.items)
        ],
        created_at=p.created_at,
        closed_at=p.closed_at,
        votes=p.votes,
        voters=p.voters,
    )


def _voter(value: str) -> str:
    if not _VOTER.match(value):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Missing or bad voter id.")
    return value


@router.post("/v1/arena/polls", status_code=status.HTTP_201_CREATED)
async def create_poll(body: PollIn, principal: PrincipalDep, db: DbDep) -> PollCreatedOut:
    await enforce(db, "account", str(principal.workspace_id))
    make = arena.create_from_surgeon if body.kind == "surgeon" else arena.create_from_script
    try:
        token, poll = await run_in_threadpool(
            make, db.engine, principal.workspace_id, body.run_id, title=body.title
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return PollCreatedOut(**_poll(poll).model_dump(), token=token, path=f"/a/{token}")


@router.get("/v1/arena/polls")
async def list_polls(principal: PrincipalDep, db: DbDep) -> list[PollOut]:
    polls = await run_in_threadpool(arena.list_polls, db.engine, principal.workspace_id)
    return [_poll(p) for p in polls]


@router.get("/v1/arena/polls/{poll_id}")
async def poll_results(poll_id: uuid.UUID, principal: PrincipalDep, db: DbDep) -> PollResultsOut:
    result = await run_in_threadpool(arena.results, db.engine, principal.workspace_id, poll_id)
    if result is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such poll.")
    poll = result.poll
    listed = await run_in_threadpool(arena.list_polls, db.engine, principal.workspace_id)
    counted = next((p for p in listed if p.id == poll.id), poll)
    return PollResultsOut(
        poll=_poll(counted),
        strengths=result.strengths,
        beat_original=[
            BeatOut(item=b.item, chance=b.chance, ci_low=b.ci_low, ci_high=b.ci_high, votes=b.votes)
            for b in result.beat_original
        ],
        votes=result.votes,
        skips=result.skips,
        voters=result.voters,
        alpha=result.alpha,
        alpha_units=result.alpha_units,
        votes_needed_60_40=result.votes_needed_60_40,
        min_voters=MIN_VOTERS,
    )


@router.post("/v1/arena/polls/{poll_id}/close", status_code=status.HTTP_204_NO_CONTENT)
async def close_poll(poll_id: uuid.UUID, principal: PrincipalDep, db: DbDep) -> Response:
    if not await run_in_threadpool(arena.close_poll, db.engine, principal.workspace_id, poll_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such poll.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/v1/arena/preferences.jsonl")
async def export_preferences(principal: PrincipalDep, db: DbDep) -> Response:
    """Text preference pairs (prompt, chosen, rejected) for future DPO training of the rewriter."""
    pairs = await run_in_threadpool(arena.preferences, db.engine, principal.workspace_id)
    body = "".join(json.dumps(p, ensure_ascii=False) + "\n" for p in pairs)
    return Response(
        body,
        media_type="application/x-ndjson",
        headers={"Content-Disposition": 'attachment; filename="hooklab-preferences.jsonl"'},
    )


# Public: the link token is the capability.


async def _public(token: str, voter: str, request: Request, db: DbDep) -> PublicPollOut:
    view = await run_in_threadpool(arena.public_poll, db.engine, token)
    if view is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This poll does not exist.")
    pair = await run_in_threadpool(arena.next_pair, db.engine, token, voter) if view.open else None
    return PublicPollOut(
        kind=view.kind,
        open=view.open,
        items=[PublicPollItemOut(index=i.index, kind=i.kind, text=i.text) for i in view.items],
        pair=PairOut(left=pair[0], right=pair[1]) if pair else None,
    )


@router.get("/v1/arena/public/{poll_token}")
async def public_poll(
    poll_token: str, request: Request, db: DbDep, voter: VoterHeader
) -> PublicPollOut:
    await enforce(db, "arena_public", request_ip(request, db.settings))
    return await _public(poll_token, _voter(voter), request, db)


@router.post("/v1/arena/public/{poll_token}/votes")
async def cast_vote(
    poll_token: str, body: VoteIn, request: Request, db: DbDep, voter: VoterHeader
) -> PublicPollOut:
    await enforce(db, "arena_public", request_ip(request, db.settings))
    who = _voter(voter)
    try:
        await run_in_threadpool(
            arena.vote, db.engine, poll_token, who, body.left, body.right, body.winner
        )
    except arena.VoteError as exc:
        code = status.HTTP_404_NOT_FOUND if "No such" in str(exc) else status.HTTP_409_CONFLICT
        raise HTTPException(code, str(exc)) from exc
    return await _public(poll_token, who, request, db)


@router.get("/v1/arena/public/{poll_token}/items/{index}/media", response_class=FileResponse)
async def public_media(poll_token: str, index: int, request: Request, db: DbDep) -> FileResponse:
    """The opening of one video item (a 360p proxy), for an open poll only."""
    await enforce(db, "arena_public", request_ip(request, db.settings))
    found = await run_in_threadpool(arena.public_media, db.engine, poll_token, index)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such clip.")
    run_id, name = found
    try:
        with db.storage.local_path(surgeon_store.run_key(run_id, name)) as path:
            local = path
    except StorageError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "The clip is gone.") from None
    return FileResponse(
        local,
        media_type="video/mp4",
        content_disposition_type="inline",
        headers={"Cache-Control": "private, max-age=600", "X-Content-Type-Options": "nosniff"},
    )
