"""The public projection merges back-to-back dead windows into one stretch."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from hooklab_core.share import project

BASE = Path(__file__).resolve().parents[1].parent / "evals" / "agent_scenarios" / "base_report.json"


def test_back_to_back_dead_windows_become_one_stretch() -> None:
    payload = json.loads(BASE.read_text(encoding="utf-8"))
    out = project(payload, datetime(2026, 12, 12, tzinfo=UTC))
    assert out.dead_windows == 5
    assert [(m.label, m.t) for m in out.moments] == [("Nothing happens", 0.0)]
    assert "from 0.0 to 2.5 s" in out.moments[0].detail


def test_separate_dead_stretches_stay_apart() -> None:
    payload = json.loads(BASE.read_text(encoding="utf-8"))
    evidence = [e for e in payload["timeline"]["evidence"] if e["kind"] != "dead_window"]
    for i, t in enumerate((0.0, 0.5, 3.0)):
        evidence.append(
            {
                "id": f"ev.dead.x{i}",
                "kind": "dead_window",
                "label": "Dead moment",
                "t": t,
                "value": 0.0,
                "unit": "0-1",
                "detail": "x",
            }
        )
    payload["timeline"]["evidence"] = evidence
    out = project(payload, datetime(2026, 12, 12, tzinfo=UTC))
    assert [m.t for m in out.moments] == [0.0, 3.0]
    assert "from 0.0 to 1.0 s" in out.moments[0].detail
    assert "from 3.0 to 3.5 s" in out.moments[1].detail
