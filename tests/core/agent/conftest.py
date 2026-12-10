"""Shared agent test data: the sample report (real pipeline output on a synthetic video)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from hooklab_core.report import Report

BASE_REPORT = Path(__file__).resolve().parents[3] / "evals" / "agent_scenarios" / "base_report.json"


@pytest.fixture
def sample_report() -> Report:
    return Report.model_validate(json.loads(BASE_REPORT.read_text(encoding="utf-8")))
