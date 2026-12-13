"""Caption review: the words speech recognition was unsure of, and the creator dictionary."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field

from hooklab_api.security import PrincipalDep
from hooklab_api.state import DbDep
from hooklab_core import caption_store
from hooklab_core.captions import LOW_CONFIDENCE, MAX_TERMS, MAX_WORD_CHARS, Term, review
from hooklab_core.db import repo
from hooklab_core.report import Report

router = APIRouter(tags=["captions"])


class TermIO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    heard: str = Field(max_length=MAX_WORD_CHARS * 2)
    write: str = Field(max_length=MAX_WORD_CHARS * 2)


class DictionaryIO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    terms: list[TermIO] = Field(max_length=MAX_TERMS)


class CaptionWordOut(BaseModel):
    index: int
    start: float
    end: float
    heard: str = Field(description="What speech recognition wrote.")
    text: str = Field(description="What the caption will say, after the dictionary.")
    probability: float | None
    low_confidence: bool
    from_dictionary: bool


class CaptionsOut(BaseModel):
    low_confidence_below: float
    words: list[CaptionWordOut]


def _io(terms: list[Term]) -> DictionaryIO:
    return DictionaryIO(terms=[TermIO(heard=t.heard, write=t.write) for t in terms])


@router.get("/v1/captions/dictionary")
async def get_dictionary(principal: PrincipalDep, db: DbDep) -> DictionaryIO:
    terms = await run_in_threadpool(caption_store.load_terms, db.engine, principal.workspace_id)
    return _io(terms)


@router.put("/v1/captions/dictionary")
async def put_dictionary(body: DictionaryIO, principal: PrincipalDep, db: DbDep) -> DictionaryIO:
    """Replace the workspace's caption dictionary: one heard word and how to write it."""
    wanted = [Term(heard=t.heard, write=t.write) for t in body.terms]
    terms = await run_in_threadpool(
        caption_store.save_terms, db.engine, principal.workspace_id, wanted
    )
    return _io(terms)


@router.get("/v1/reports/{report_id}/captions")
async def get_captions(report_id: uuid.UUID, principal: PrincipalDep, db: DbDep) -> CaptionsOut:
    """Every spoken word with the caption it becomes; unsure words are flagged for review."""
    row = await run_in_threadpool(repo.get_report, db.engine, principal.workspace_id, report_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such report.")
    terms = await run_in_threadpool(caption_store.load_terms, db.engine, principal.workspace_id)
    words = review(Report.model_validate(row.payload).timeline, terms)
    return CaptionsOut(
        low_confidence_below=LOW_CONFIDENCE,
        words=[
            CaptionWordOut(
                index=w.index,
                start=w.start,
                end=w.end,
                heard=w.heard,
                text=w.text,
                probability=w.probability,
                low_confidence=w.low_confidence,
                from_dictionary=w.from_dictionary,
            )
            for w in words
        ],
    )
