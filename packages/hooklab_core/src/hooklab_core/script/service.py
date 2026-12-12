"""Script Doctor and Creator Voice for one deployment: what the API, the agent tools and the MCP
server share. Build it with :func:`build_script_service`; every part degrades on its own (no
model: no score; no calibration: no score; no LLM: template rewrites; no embedder: examples by
shared words)."""

from __future__ import annotations

import logging
import secrets
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Final

from sqlalchemy import Engine

from hooklab_core.agent.llm import LlmService
from hooklab_core.retrieval.embed import EmbedderUnavailable, TextEmbedder
from hooklab_core.scoring import Scorer
from hooklab_core.script import store
from hooklab_core.script.calibration import load_calibration
from hooklab_core.script.doctor import (
    MAX_EXAMPLES,
    DoctorResult,
    ScriptDoctor,
    VoiceContext,
)
from hooklab_core.script.features import hook_from_script
from hooklab_core.script.scorer import TextModel, TextScorer
from hooklab_core.script.voice import VoiceDoc, build_profile, index_lines

log = logging.getLogger(__name__)

MAX_NAME: Final = 80


def blind_pair(voiced: Sequence[str], plain: Sequence[str]) -> tuple[str, str] | None:
    """(voiced line, plain line) for a blind test: the best-ranked voiced rewrite that the run
    without the voice did not also write, against the best rewrite without the voice. None when
    the voice changed nothing."""
    if not plain:
        return None
    seen = {" ".join(p.casefold().split()) for p in plain}
    for line in voiced:
        if " ".join(line.casefold().split()) not in seen:
            return line, plain[0]
    return None


class NotFound(LookupError):
    """No such voice, run or test in this workspace."""


@dataclass(frozen=True)
class BlindTest:
    id: uuid.UUID
    run_id: uuid.UUID
    options: list[str]
    choice: int | None
    voiced_index: int | None  # revealed only after the creator picks


def _text_model(scorer: Scorer | None) -> TextModel | None:
    return scorer if scorer is not None and hasattr(scorer, "text_member_scores") else None  # type: ignore[return-value]


class ScriptService:
    def __init__(
        self,
        engine: Engine | None,
        doctor: ScriptDoctor,
        embedder: TextEmbedder | None,
    ) -> None:
        self.engine = engine
        self.doctor = doctor
        self.embedder = embedder

    @property
    def scorer(self) -> TextScorer:
        return self.doctor.scorer

    def _engine(self) -> Engine:
        if self.engine is None:
            raise RuntimeError("Creator Voice needs the database (set HOOKLAB_DATABASE_URL)")
        return self.engine

    def _embed_passages(self, texts: Sequence[str]) -> list[list[float]] | None:
        if self.embedder is None or not texts:
            return None
        try:
            return self.embedder.embed_passages(list(texts))
        except EmbedderUnavailable:
            return None

    def _embed_query(self, text_in: str) -> list[float] | None:
        if self.embedder is None:
            return None
        try:
            return self.embedder.embed(text_in)
        except EmbedderUnavailable:
            return None

    # Creator Voice.

    def create_voice(
        self, workspace_id: uuid.UUID, name: str, docs: Sequence[VoiceDoc]
    ) -> store.VoiceRow:
        name = " ".join(name.split())[:MAX_NAME] or "My voice"
        profile = build_profile(docs)
        vectors = self._embed_passages(index_lines(profile))
        voice_id = store.create_voice(self._engine(), workspace_id, name, profile, vectors)
        row = store.get_voice(self._engine(), workspace_id, voice_id)
        if row is None:  # pragma: no cover (just written in the same workspace)
            raise NotFound("voice")
        return row

    def voice(self, workspace_id: uuid.UUID, voice_id: uuid.UUID) -> store.VoiceRow:
        row = store.get_voice(self._engine(), workspace_id, voice_id)
        if row is None:
            raise NotFound("No such voice in this workspace.")
        return row

    def voice_context(
        self, workspace_id: uuid.UUID, voice_id: uuid.UUID, hook: str
    ) -> VoiceContext:
        row = self.voice(workspace_id, voice_id)
        examples = store.voice_examples(
            self._engine(), workspace_id, voice_id, hook, self._embed_query(hook), MAX_EXAMPLES
        )
        return VoiceContext(name=row.name, profile=row.profile, examples=examples)

    # Script Doctor.

    def analyze(
        self, workspace_id: uuid.UUID, script: str, voice_id: uuid.UUID | None
    ) -> tuple[uuid.UUID | None, DoctorResult]:
        run_key = f"script-{uuid.uuid4()}"
        voice = None
        if voice_id is not None:
            voice = self.voice_context(
                workspace_id, voice_id, hook_from_script(script, self.doctor.hook_words)
            )
        result = self.doctor.run(
            workspace_id=workspace_id, run_id=run_key, script=script, voice=voice
        )
        if self.engine is None:
            return None, result
        run_id = store.save_run(
            self.engine, workspace_id, voice_id, script, result.model_dump(mode="json")
        )
        return run_id, result

    def run(self, workspace_id: uuid.UUID, run_id: uuid.UUID) -> store.RunRow:
        row = store.get_run(self._engine(), workspace_id, run_id)
        if row is None:
            raise NotFound("No such Script Doctor run in this workspace.")
        return row

    def blind_test(self, workspace_id: uuid.UUID, run_id: uuid.UUID) -> BlindTest:
        """Pair the run's best voiced rewrite with the best rewrite written without the voice,
        in random order, so the creator can pick the one that sounds like them."""
        row = self.run(workspace_id, run_id)
        if row.voice_id is None:
            raise ValueError("this run used no Creator Voice, so there is nothing to compare")
        result = DoctorResult.model_validate(row.result)
        if not result.rewrites:
            raise ValueError("this run has no rewrites")
        pair = blind_pair(
            [r.text for r in result.rewrites], self._plain_texts(workspace_id, result)
        )
        if pair is None:
            raise ValueError(
                "Every rewrite in your voice also came out without it, so there is nothing to "
                "compare. Try a longer script or a voice with more lines."
            )
        voiced, plain = pair
        voiced_index = secrets.randbelow(2)
        options = [plain, plain]
        options[voiced_index] = voiced
        test = store.create_test(
            self._engine(), workspace_id, run_id, row.voice_id, options, voiced_index
        )
        return BlindTest(test.id, run_id, test.options, None, None)

    def _plain_texts(self, workspace_id: uuid.UUID, result: DoctorResult) -> list[str]:
        plain = self.doctor.run(
            workspace_id=workspace_id,
            run_id=f"blind-{uuid.uuid4()}",
            script=result.hook,
            voice=None,
        )
        if plain.source != result.source:
            log.info("blind test sources differ (%s vs %s)", result.source, plain.source)
        return [r.text for r in plain.rewrites]

    def answer(self, workspace_id: uuid.UUID, test_id: uuid.UUID, choice: int) -> BlindTest:
        test = store.answer_test(self._engine(), workspace_id, test_id, choice)
        if test is None:
            raise NotFound("No such blind test in this workspace.")
        return BlindTest(test.id, test.run_id, test.options, test.choice, test.voiced_index)

    def tally(self, workspace_id: uuid.UUID, voice_id: uuid.UUID) -> dict[str, Any]:
        answered, voiced = store.blind_tally(self._engine(), workspace_id, voice_id)
        return {"answered": answered, "picked_voiced": voiced}


def build_script_service(
    *,
    engine: Engine | None,
    scorer: Scorer | None,
    embedder: TextEmbedder | None,
    llm: LlmService | None,
) -> ScriptService:
    model = _text_model(scorer)
    calibration = load_calibration(model.version) if model is not None else None
    text_scorer = TextScorer(model, embedder, calibration)
    return ScriptService(engine, ScriptDoctor(text_scorer, llm), embedder)
