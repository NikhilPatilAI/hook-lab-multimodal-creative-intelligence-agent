"""Per frame visual statistics: motion energy, brightness, colourfulness."""

from __future__ import annotations

import numpy as np
import pytest
from hypothesis import given
from hypothesis.extra.numpy import arrays

from hooklab_core.perception.visual import brightness, colorfulness, motion_energy, to_gray


def test_identical_frames_have_no_motion() -> None:
    g = np.full((8, 8), 100, np.uint8)
    assert motion_energy(g, g) == 0.0


def test_black_to_white_is_full_motion() -> None:
    assert motion_energy(np.zeros((4, 4), np.uint8), np.full((4, 4), 255, np.uint8)) == 1.0


@given(arrays(np.uint8, (6, 5)), arrays(np.uint8, (6, 5)))
def test_motion_is_bounded_and_symmetric(a: np.ndarray, b: np.ndarray) -> None:
    e = motion_energy(a, b)
    assert 0.0 <= e <= 1.0
    assert e == motion_energy(b, a)


def test_brightness_runs_from_black_to_white() -> None:
    assert brightness(np.zeros((4, 4), np.uint8)) == 0.0
    assert brightness(np.full((4, 4), 255, np.uint8)) == 1.0


def test_gray_frame_has_no_colour() -> None:
    assert colorfulness(np.full((8, 8, 3), 128, np.uint8)) == 0.0


def test_saturated_frame_is_colourful() -> None:
    frame = np.zeros((8, 8, 3), np.uint8)
    frame[:4, :, 0] = 255
    frame[4:, :, 2] = 255
    assert colorfulness(frame) == pytest.approx(272.6, abs=0.5)


@given(arrays(np.uint8, (4, 4, 3)))
def test_colourfulness_is_never_negative(frame: np.ndarray) -> None:
    assert colorfulness(frame) >= 0.0


def test_to_gray_keeps_the_frame_size() -> None:
    frame = np.zeros((6, 4, 3), np.uint8)
    frame[..., 1] = 255
    gray = to_gray(frame)
    assert gray.shape == (6, 4)
    assert gray.dtype == np.uint8
    assert int(gray[0, 0]) == 150
