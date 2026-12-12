"""Script Doctor's measured numbers, written by ``ml/eval/text_branch.py`` (``make eval-text``).

The interval, the null-edit margin, the hook length and the feature links all come from that
eval of one model version. A different model has no calibration, so Script Doctor shows no
score for it until the eval runs again: never a number that was not measured.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Final

from pydantic import BaseModel, ConfigDict, ValidationError

log = logging.getLogger(__name__)

CALIBRATION_PATH: Final = Path(__file__).resolve().parents[1] / "assets" / "script_doctor.json"


class FeatureLink(BaseModel):
    """How the train hooks with a feature differed in label from those without it."""

    model_config = ConfigDict(frozen=True)

    n_with: int
    diff: float | None
    diff_ci_low: float | None
    diff_ci_high: float | None

    @property
    def clear(self) -> bool:
        """The 95% interval of the difference excludes zero."""
        if self.diff_ci_low is None or self.diff_ci_high is None:
            return False
        return self.diff_ci_low > 0 or self.diff_ci_high < 0


class Calibration(BaseModel):
    model_config = ConfigDict(frozen=True)

    model_version: str
    measured_at: str
    halfwidth: float
    test_coverage: float
    srocc: dict[str, float] | float
    margin: float
    hook_words: int
    train_hooks: int
    train_devanagari: int
    train_roman_hinglish: int
    features: dict[str, FeatureLink]


def load_calibration(model_version: str, path: Path = CALIBRATION_PATH) -> Calibration | None:
    try:
        calibration = Calibration.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValidationError) as exc:
        log.warning("Script Doctor calibration not loaded (%s)", type(exc).__name__)
        return None
    if calibration.model_version != model_version:
        log.warning(
            "Script Doctor calibration is for %s, not %s: run make eval-text",
            calibration.model_version,
            model_version,
        )
        return None
    return calibration
