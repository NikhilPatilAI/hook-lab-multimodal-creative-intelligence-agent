"""The agent graphs (LangGraph) and the service that runs them.

Analyze graph::

    load_report → diagnose → route ─┬─ ask_context (interrupt: a question) → diagnose
                                    ├─ covers (interrupt: approval) ─┐
                                    ├─ rewrite ──────────────────────┤
                                    ├─ surgeon_loop ─────────────────┤
                                    └────────────────────────────────┴→ compose_report

Chat graph (one turn per invoke, history kept by the checkpointer)::

    load_report → respond (at most 3 tool calls, then an answer)

Each node has its own tool allow-list (``NODE_TOOLS``), enforced by the gateway. The score in
every result is copied from the trained model's block by code; the LLM never touches it.
"""

from __future__ import annotations

import json
import operator
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Annotated, Any, Final, Literal, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from hooklab_core.agent.gateway import ApprovalRequired, ForbiddenTool, ToolCallRecord, ToolGateway
from hooklab_core.agent.grounding import (
    ChatAnswer,
    Diagnosis,
    check_output,
    template_chat_answer,
    template_diagnosis,
)
from hooklab_core.agent.llm import BudgetExceeded, LlmFailed, LlmService, LlmUnavailable
from hooklab_core.agent.prompts import (
    Message,
    build_chat_messages,
    build_diagnose_messages,
    new_canary,
)
from hooklab_core.report import Report

NODE_TOOLS: Final[dict[str, frozenset[str]]] = {
    "load_report": frozenset({"extract_timeline", "explain_score"}),
    "diagnose": frozenset(),
    "ask_context": frozenset(),
    "surgeon_loop": frozenset({"propose_edits", "render_variant", "rescore_variant"}),
    "rewrite": frozenset({"rewrite_hook", "get_creator_voice"}),
    "covers": frozenset({"extract_cover_candidates", "generate_cover_variant"}),
    "compose_report": frozenset(),
    "respond": frozenset(
        {"explain_score", "extract_timeline", "score_hook", "search_hook_library"}
    ),
}
CHAT_TOOL_STEPS: Final = 3
TOOL_RESULT_CHARS: Final = 4000

ASK_CONTEXT_QUESTION: Final = (
    "The model is unsure about this video: it looks unlike the videos it learned from, or its "
    "range is wide. What is the video about, who is it for, and where will you post it?"
)

Route = Literal["ask_context", "covers", "rewrite", "surgeon_loop", "compose_report"]


class AgentError(RuntimeError):
    """The run could not start (for example, the report is not in this workspace)."""


class AnalyzeState(TypedDict, total=False):
    workspace_id: str
    report_id: str
    run_id: str
    wants_covers: bool
    wants_rewrite: bool
    canary: str
    report: dict[str, Any]
    context: str | None
    route: str
    diagnosis: dict[str, Any]
    diagnosis_source: str
    surgeon: dict[str, Any]
    rewrite: dict[str, Any]
    covers: dict[str, Any]
    final: dict[str, Any]
    trace: Annotated[list[dict[str, Any]], operator.add]


class ChatState(TypedDict, total=False):
    workspace_id: str
    report_id: str
    run_id: str
    canary: str
    report: dict[str, Any]
    question: str
    answer: dict[str, Any]
    history: Annotated[list[Message], operator.add]
    turns: Annotated[list[dict[str, Any]], operator.add]
    trace: Annotated[list[dict[str, Any]], operator.add]


@dataclass(frozen=True)
class AgentConfig:
    interval_width_max: float = 30.0
    surgeon_percentile: float = 40.0
    max_surgeon_iterations: int = 3
    run_budget_inr: float = 5.0


GatewayFactory = Callable[[uuid.UUID, str], ToolGateway]


def _tool_event(record: ToolCallRecord) -> dict[str, Any]:
    return {
        "kind": "tool",
        "node": record.node,
        "tool": record.tool,
        "args": record.args,
        "status": record.status,
        "error": record.error,
        "duration_ms": record.duration_ms,
        "cost_inr": record.cost_inr,
        "replayed": record.replayed,
        "summary": _summarize(record),
    }


def _summarize(record: ToolCallRecord) -> str:
    result = record.result or {}
    if record.status == "unavailable":
        return str(result.get("reason", "unavailable"))
    if record.status != "ok":
        return record.error or record.status
    if "evidence" in result:
        return f"{len(result['evidence'])} evidence items, score {result['score']['status']}"
    if "timeline" in result:
        return f"timeline with {len(result['timeline']['windows'])} windows"
    if "score" in result and isinstance(result["score"], dict):
        return f"score {result['score']['status']}"
    if "edits" in result:
        return f"{len(result['edits'])} edits proposed"
    if "proven" in result:
        return f"variant {result['variant_id']}: {'proven' if result['proven'] else 'not proven'}"
    if "rendered" in result:
        return f"variant {result['variant_id']} found"
    return "ok"


class _Runner:
    """Shared node logic for both graphs."""

    def __init__(self, make_gateway: GatewayFactory, llm: LlmService, config: AgentConfig) -> None:
        self.make_gateway = make_gateway
        self.llm = llm
        self.config = config

    def gateway(self, state: AnalyzeState | ChatState) -> ToolGateway:
        return self.make_gateway(uuid.UUID(state["workspace_id"]), state["run_id"])

    def load_report(self, state: AnalyzeState | ChatState) -> dict[str, Any]:
        gateway = self.gateway(state)
        allowed = NODE_TOOLS["load_report"]
        args = {"report_id": state["report_id"]}
        timeline = gateway.call("extract_timeline", args, allowed=allowed, node="load_report")
        explain = gateway.call("explain_score", args, allowed=allowed, node="load_report")
        trace = [_tool_event(timeline), _tool_event(explain)]
        if timeline.result is None or explain.result is None:
            raise AgentError(timeline.error or explain.error or "the report could not be loaded")
        report = Report(
            score=explain.result["score"],
            timeline=timeline.result["timeline"],
            limitations=explain.result["limitations"],
        )
        return {"report": report.model_dump(mode="json"), "trace": trace}

    def _llm(
        self,
        state: AnalyzeState | ChatState,
        task: str,
        messages: list[Message],
        *,
        fresh: bool = False,
    ) -> tuple[str | None, dict[str, Any]]:
        event: dict[str, Any] = {"kind": "llm", "task": task}
        try:
            result = self.llm.complete(
                workspace_id=uuid.UUID(state["workspace_id"]),
                run_id=state["run_id"],
                task=task,
                messages=messages,
                canary=state["canary"],
                fresh=fresh,
            )
        except LlmUnavailable:
            return None, {**event, "status": "unavailable"}
        except BudgetExceeded as exc:
            return None, {**event, "status": "budget", "error": str(exc)}
        except LlmFailed as exc:
            return None, {**event, "status": "error", "error": str(exc)}
        event.update(
            status="ok",
            model=result.model,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            cost_inr=result.cost_inr,
            cached=result.cached,
        )
        return result.text, event

    def _reject(self, state: AnalyzeState | ChatState, task: str, messages: list[Message]) -> None:
        self.llm.discard(
            workspace_id=uuid.UUID(state["workspace_id"]),
            task=task,
            messages=messages,
            canary=state["canary"],
        )


class AnalyzeGraph(_Runner):
    def diagnose(self, state: AnalyzeState) -> dict[str, Any]:
        report = Report.model_validate(state["report"])
        ids = {ev.id for ev in report.timeline.evidence}
        messages = build_diagnose_messages(report, state["canary"], context=state.get("context"))
        trace: list[dict[str, Any]] = []
        for attempt in (1, 2):
            raw, event = self._llm(state, "diagnose", messages, fresh=attempt > 1)
            if raw is None:
                trace.append({**event, "attempt": attempt})
                break
            checked = check_output(raw, Diagnosis, ids, canary=state["canary"])
            trace.append({**event, "attempt": attempt, "violation": checked.violation})
            if checked.value is not None:
                return {
                    "diagnosis": checked.value.model_dump(mode="json"),
                    "diagnosis_source": "llm",
                    "trace": trace,
                }
            self._reject(state, "diagnose", messages)
        fallback = template_diagnosis(report)
        trace.append({"kind": "fallback", "node": "diagnose", "to": "template"})
        return {
            "diagnosis": fallback.model_dump(mode="json"),
            "diagnosis_source": "template",
            "trace": trace,
        }

    def route(self, state: AnalyzeState) -> dict[str, Any]:
        score = Report.model_validate(state["report"]).score
        chosen: Route = "compose_report"
        reason = "light report"
        if score.status == "ok" and state.get("context") is None:
            low, high = score.interval_90 or (0.0, 0.0)
            if score.out_of_distribution:
                chosen, reason = "ask_context", "the video is out of distribution"
            elif high - low > self.config.interval_width_max:
                chosen, reason = "ask_context", "the 90% interval is wide"
        if chosen == "compose_report":
            if state.get("wants_covers"):
                chosen, reason = "covers", "the creator asked for covers"
            elif state.get("wants_rewrite"):
                chosen, reason = "rewrite", "the creator asked for a rewrite"
            elif (
                score.status == "ok"
                and score.percentile is not None
                and score.percentile < self.config.surgeon_percentile
            ):
                chosen, reason = "surgeon_loop", "the score is below the library's 40th percentile"
        return {"route": chosen, "trace": [{"kind": "route", "to": chosen, "reason": reason}]}

    def ask_context(self, state: AnalyzeState) -> dict[str, Any]:
        reply = interrupt({"type": "question", "question": ASK_CONTEXT_QUESTION})
        answer = (
            str((reply or {}).get("answer", "")).strip()[:1000] if isinstance(reply, dict) else ""
        )
        return {
            "context": answer or "(no answer)",
            "trace": [{"kind": "resume", "node": "ask_context", "answered": bool(answer)}],
        }

    def surgeon_loop(self, state: AnalyzeState) -> dict[str, Any]:
        """Propose edits from the evidence, then read each one's rendered variant and score from
        the report's finished Hook Surgeon run. The agent never renders or scores itself, and it
        reports an edit as proven only when the run did."""
        gateway = self.gateway(state)
        allowed = NODE_TOOLS["surgeon_loop"]
        report_id = state["report_id"]
        trace: list[dict[str, Any]] = []
        spent = self.llm.ledger.spent_run(state["run_id"])
        if spent >= self.config.run_budget_inr:
            outcome = "stopped: the run's budget is spent"
            return {"surgeon": {"iterations": 0, "outcome": outcome}, "trace": trace}
        proposed = gateway.call(
            "propose_edits", {"report_id": report_id}, allowed=allowed, node="surgeon_loop"
        )
        trace.append(_tool_event(proposed))
        if proposed.status != "ok" or not proposed.result:
            outcome = _summarize(proposed)
            return {"surgeon": {"iterations": 0, "outcome": outcome}, "trace": trace}
        best: dict[str, Any] | None = None
        outcome = "no proposed edit cleared the noise margin"
        iterations = 0
        for edit in proposed.result.get("edits", [])[: self.config.max_surgeon_iterations]:
            if spent >= self.config.run_budget_inr:
                outcome = "stopped: the run's budget is spent"
                break
            iterations += 1
            found = gateway.call(
                "render_variant",
                {"report_id": report_id, "edits": [edit["kind"]]},
                allowed=allowed,
                node="surgeon_loop",
            )
            spent += found.cost_inr
            trace.append(_tool_event(found))
            if found.status != "ok" or not found.result:
                outcome = _summarize(found)
                if "has not run" in outcome:
                    break
                continue
            scored = gateway.call(
                "rescore_variant",
                {"report_id": report_id, "variant_id": found.result["variant_id"]},
                allowed=allowed,
                node="surgeon_loop",
            )
            spent += scored.cost_inr
            trace.append(_tool_event(scored))
            result = scored.result or {}
            better = best is None or result.get("gain_low", 0.0) > best["gain_low"]
            if scored.status == "ok" and result.get("proven") and better:
                best = {**result, "label": edit["label"]}
        if best is not None:
            outcome = (
                f"proven: {best['label']} (predicted {best['gain_mean']:+.1f} points, "
                f"at least {best['gain_low']:+.1f})"
            )
        return {"surgeon": {"iterations": iterations, "outcome": outcome}, "trace": trace}

    def rewrite(self, state: AnalyzeState) -> dict[str, Any]:
        record = self.gateway(state).call(
            "rewrite_hook",
            {"report_id": state["report_id"]},
            allowed=NODE_TOOLS["rewrite"],
            node="rewrite",
        )
        return {
            "rewrite": {"status": record.status, "detail": _summarize(record)},
            "trace": [_tool_event(record)],
        }

    def covers(self, state: AnalyzeState) -> dict[str, Any]:
        gateway = self.gateway(state)
        allowed = NODE_TOOLS["covers"]
        candidates = gateway.call(
            "extract_cover_candidates",
            {"report_id": state["report_id"]},
            allowed=allowed,
            node="covers",
        )
        trace = [_tool_event(candidates)]
        if candidates.status != "ok" or not candidates.result:
            return {
                "covers": {"status": "unavailable", "detail": _summarize(candidates)},
                "trace": trace,
            }
        candidate_ids = [str(c) for c in candidates.result.get("candidate_ids", [])] or ["c0"]
        spec = gateway.registry["generate_cover_variant"]
        reply = interrupt(
            {
                "type": "approval",
                "tool": "generate_cover_variant",
                "message": "Generate a cover variant with an image model? This is a paid call.",
                "est_cost_inr": spec.est_cost_inr,
            }
        )
        approved = isinstance(reply, dict) and reply.get("approved") is True
        trace.append({"kind": "resume", "node": "covers", "approved": approved})
        if not approved:
            return {
                "covers": {"status": "declined", "detail": "The creator declined."},
                "trace": trace,
            }
        args = {"report_id": state["report_id"], "candidate_id": candidate_ids[0]}
        try:
            record = gateway.call(
                "generate_cover_variant", args, allowed=allowed, node="covers", approved=True
            )
        except ApprovalRequired:  # pragma: no cover - approved=True is always passed
            raise
        trace.append(_tool_event(record))
        return {
            "covers": {
                "status": record.status,
                "detail": _summarize(record),
                "result": record.result,
            },
            "trace": trace,
        }

    def compose_report(self, state: AnalyzeState) -> dict[str, Any]:
        report = Report.model_validate(state["report"])
        final = {
            "score": report.score.model_dump(mode="json"),
            "diagnosis": state.get("diagnosis"),
            "diagnosis_source": state.get("diagnosis_source"),
            "route": state.get("route"),
            "context": state.get("context"),
            "surgeon": state.get("surgeon"),
            "rewrite": state.get("rewrite"),
            "covers": state.get("covers"),
            "limitations": report.limitations,
        }
        return {"final": final, "trace": [{"kind": "done", "node": "compose_report"}]}


class ChatGraph(_Runner):
    def maybe_load(self, state: ChatState) -> dict[str, Any]:
        if state.get("report"):
            return {}
        return self.load_report(state)

    def respond(self, state: ChatState) -> dict[str, Any]:
        report = Report.model_validate(state["report"])
        ids = {ev.id for ev in report.timeline.evidence}
        question = state["question"]
        allowed = NODE_TOOLS["respond"]
        gateway = self.gateway(state)
        trace: list[dict[str, Any]] = [{"kind": "turn", "question": question}]
        tool_results: list[str] = []
        retries_left = 1
        fresh = False
        answer: ChatAnswer | None = None
        source = "template"
        while answer is None:
            messages = build_chat_messages(
                report,
                state["canary"],
                state.get("history", []),
                question,
                tools=sorted(allowed),
                tool_results=tool_results,
            )
            raw, event = self._llm(state, "chat", messages, fresh=fresh)
            if raw is None:
                trace.append(event)
                break
            checked = check_output(raw, ChatAnswer, ids, canary=state["canary"])
            step = checked.value
            violation: str | None = checked.violation
            if step is not None and step.action == "call_tool":
                if len(tool_results) >= CHAT_TOOL_STEPS:
                    violation = "too_many_tools"
                else:
                    name = step.tool or ""
                    args = dict(step.args or {})
                    spec = gateway.registry.get(name)
                    if spec is not None and "report_id" in spec.input_model.model_fields:
                        # Always this chat's report, whatever the model asked for.
                        args["report_id"] = state["report_id"]
                    try:
                        record = gateway.call(name, args, allowed=allowed, node="respond")
                    except (ForbiddenTool, ApprovalRequired):
                        violation = "forbidden_tool"
                        trace.append({**event, "violation": violation, "tool": name})
                        trace.append(
                            {"kind": "tool", "node": "respond", "tool": name, "status": "forbidden"}
                        )
                    else:
                        trace.append({**event, "violation": None})
                        trace.append(_tool_event(record))
                        body = (
                            record.result if record.result is not None else {"error": record.error}
                        )
                        tool_results.append(
                            json.dumps({"tool": name, "result": body})[:TOOL_RESULT_CHARS]
                        )
                        continue
            if violation is None and step is not None:
                trace.append({**event, "violation": None})
                answer, source = step, "llm"
                break
            if violation != "forbidden_tool":
                trace.append({**event, "violation": violation})
            self._reject(state, "chat", messages)
            fresh = True
            if retries_left == 0:
                break
            retries_left -= 1
        if answer is None:
            answer = template_chat_answer(report, question)
            trace.append({"kind": "fallback", "node": "respond", "to": "template"})
        body = {
            "answer": answer.answer,
            "evidence_ids": answer.evidence_ids,
            "source": source,
        }
        history: list[Message] = [
            {"role": "user", "content": f"The creator asks: {question}"},
            {
                "role": "assistant",
                "content": json.dumps(
                    {
                        "action": "answer",
                        "answer": answer.answer,
                        "evidence_ids": answer.evidence_ids,
                    }
                ),
            },
        ]
        turn = {"question": question, **body}
        return {"answer": body, "history": history, "turns": [turn], "trace": trace}


def _after_route(state: AnalyzeState) -> str:
    return state["route"]


def build_analyze_graph(runner: AnalyzeGraph, checkpointer: BaseCheckpointSaver[Any]) -> Any:
    graph = StateGraph(AnalyzeState)
    graph.add_node("load_report", runner.load_report)
    graph.add_node("diagnose", runner.diagnose)
    graph.add_node("route", runner.route)
    graph.add_node("ask_context", runner.ask_context)
    graph.add_node("surgeon_loop", runner.surgeon_loop)
    graph.add_node("rewrite", runner.rewrite)
    graph.add_node("covers", runner.covers)
    graph.add_node("compose_report", runner.compose_report)
    graph.add_edge(START, "load_report")
    graph.add_edge("load_report", "diagnose")
    graph.add_edge("diagnose", "route")
    graph.add_conditional_edges(
        "route",
        _after_route,
        ["ask_context", "covers", "rewrite", "surgeon_loop", "compose_report"],
    )
    graph.add_edge("ask_context", "diagnose")
    for node in ("covers", "rewrite", "surgeon_loop"):
        graph.add_edge(node, "compose_report")
    graph.add_edge("compose_report", END)
    return graph.compile(checkpointer=checkpointer)


def build_chat_graph(runner: ChatGraph, checkpointer: BaseCheckpointSaver[Any]) -> Any:
    graph = StateGraph(ChatState)
    graph.add_node("load_report", runner.maybe_load)
    graph.add_node("respond", runner.respond)
    graph.add_edge(START, "load_report")
    graph.add_edge("load_report", "respond")
    graph.add_edge("respond", END)
    return graph.compile(checkpointer=checkpointer)


@dataclass(frozen=True)
class RunView:
    thread_id: str
    kind: Literal["analyze", "chat"]
    status: Literal["done", "interrupted"]
    interrupt: dict[str, Any] | None
    result: dict[str, Any] | None
    history: list[Message]
    trace: list[dict[str, Any]]
    turns: list[dict[str, Any]] = field(default_factory=list)


class AgentService:
    """Starts, resumes and reads agent runs. State lives in the checkpointer, so a run that
    stopped at an interrupt can be resumed by a different process after a restart."""

    def __init__(
        self,
        make_gateway: GatewayFactory,
        llm: LlmService,
        checkpointer: BaseCheckpointSaver[Any],
        config: AgentConfig | None = None,
    ) -> None:
        config = config or AgentConfig()
        self.llm = llm
        self.analyze_graph = build_analyze_graph(
            AnalyzeGraph(make_gateway, llm, config), checkpointer
        )
        self.chat_graph = build_chat_graph(ChatGraph(make_gateway, llm, config), checkpointer)

    @staticmethod
    def _config(thread_id: uuid.UUID) -> dict[str, Any]:
        return {"configurable": {"thread_id": str(thread_id)}}

    def _view(self, graph: Any, kind: Literal["analyze", "chat"], thread_id: uuid.UUID) -> RunView:
        snapshot = graph.get_state(self._config(thread_id))
        values: dict[str, Any] = dict(snapshot.values or {})
        pending = None
        for task in snapshot.tasks or ():
            if task.interrupts:
                pending = dict(task.interrupts[0].value)
                break
        result = values.get("final") if kind == "analyze" else values.get("answer")
        return RunView(
            thread_id=str(thread_id),
            kind=kind,
            status="interrupted" if pending is not None else "done",
            interrupt=pending,
            result=result,
            history=list(values.get("history", [])),
            trace=list(values.get("trace", [])),
            turns=list(values.get("turns", [])),
        )

    def start_analysis(
        self,
        workspace_id: uuid.UUID,
        report_id: uuid.UUID,
        thread_id: uuid.UUID,
        *,
        wants_covers: bool = False,
        wants_rewrite: bool = False,
    ) -> RunView:
        state: AnalyzeState = {
            "workspace_id": str(workspace_id),
            "report_id": str(report_id),
            "run_id": str(thread_id),
            "wants_covers": wants_covers,
            "wants_rewrite": wants_rewrite,
            "canary": new_canary(),
            "context": None,
            "trace": [],
        }
        self.analyze_graph.invoke(state, self._config(thread_id))
        return self._view(self.analyze_graph, "analyze", thread_id)

    def resume(self, thread_id: uuid.UUID, value: dict[str, Any]) -> RunView:
        current = self._view(self.analyze_graph, "analyze", thread_id)
        if current.status != "interrupted":
            raise AgentError("this run is not waiting for an answer")
        self.analyze_graph.invoke(Command(resume=value), self._config(thread_id))
        return self._view(self.analyze_graph, "analyze", thread_id)

    def view(self, kind: Literal["analyze", "chat"], thread_id: uuid.UUID) -> RunView:
        graph = self.analyze_graph if kind == "analyze" else self.chat_graph
        return self._view(graph, kind, thread_id)

    def chat(
        self,
        workspace_id: uuid.UUID,
        report_id: uuid.UUID,
        thread_id: uuid.UUID,
        question: str,
    ) -> RunView:
        question = question.strip()[:1000]
        if not question:
            raise AgentError("ask a question")
        existing = self.chat_graph.get_state(self._config(thread_id)).values
        state: ChatState = {"question": question, "trace": []}
        if not existing:
            state = {
                **state,
                "workspace_id": str(workspace_id),
                "report_id": str(report_id),
                "run_id": str(thread_id),
                "canary": new_canary(),
                "history": [],
            }
        self.chat_graph.invoke(state, self._config(thread_id))
        return self._view(self.chat_graph, "chat", thread_id)
