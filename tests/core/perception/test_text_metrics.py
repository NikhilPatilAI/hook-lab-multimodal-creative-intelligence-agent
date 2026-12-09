"""Text readability: WCAG contrast and the platform UI safe zone."""

from __future__ import annotations

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from hooklab_core.perception.geometry import BBox
from hooklab_core.perception.safezone import META_REELS_9X16, bbox_in_zone, zone_for
from hooklab_core.perception.text_metrics import contrast_ratio, patch_contrast, relative_luminance

channel = st.integers(min_value=0, max_value=255)
rgb = st.tuples(channel, channel, channel)


def test_white_on_black_is_21_to_1() -> None:
    white = relative_luminance((255, 255, 255))
    black = relative_luminance((0, 0, 0))
    assert (white, black) == (pytest.approx(1.0), 0.0)
    assert contrast_ratio(white, black) == pytest.approx(21.0)


@given(rgb, rgb)
def test_contrast_is_symmetric_and_bounded(
    a: tuple[int, int, int], b: tuple[int, int, int]
) -> None:
    la, lb = relative_luminance(a), relative_luminance(b)
    assert 1.0 <= contrast_ratio(la, lb) <= 21.0 + 1e-9
    assert contrast_ratio(la, lb) == contrast_ratio(lb, la)


def test_black_text_on_white_patch() -> None:
    patch = np.full((40, 120, 3), 255, np.uint8)
    patch[15:25, 10:110] = 0
    assert patch_contrast(patch) == pytest.approx(21.0, abs=0.5)


def test_low_contrast_patch() -> None:
    patch = np.full((40, 120, 3), 120, np.uint8)
    patch[15:25, 10:110] = 140
    assert patch_contrast(patch) < 1.5


def test_flat_patch_has_no_contrast() -> None:
    assert patch_contrast(np.full((10, 10, 3), 77, np.uint8)) == 1.0


def test_vertical_video_uses_the_meta_reels_zone() -> None:
    assert zone_for(720, 1280) is META_REELS_9X16
    assert (META_REELS_9X16.top, META_REELS_9X16.bottom, META_REELS_9X16.side) == (0.14, 0.35, 0.06)
    assert META_REELS_9X16.source_url.startswith("https://www.facebook.com/business/")


def test_landscape_and_square_have_no_platform_zone() -> None:
    assert zone_for(1280, 720) is None
    assert zone_for(1080, 1080) is None


def test_centred_text_is_safe() -> None:
    assert bbox_in_zone(BBox(x0=0.2, y0=0.4, x1=0.8, y1=0.5), META_REELS_9X16)


@pytest.mark.parametrize(
    "box",
    [
        BBox(x0=0.1, y0=0.80, x1=0.9, y1=0.90),  # caption and audio row
        BBox(x0=0.2, y0=0.05, x1=0.8, y1=0.12),  # top bar
        BBox(x0=0.90, y0=0.40, x1=0.98, y1=0.50),  # action buttons column
    ],
)
def test_text_under_the_platform_ui_is_not_safe(box: BBox) -> None:
    assert not bbox_in_zone(box, META_REELS_9X16)


unit = st.floats(min_value=0.0, max_value=1.0, allow_nan=False)


@given(unit, unit, unit, unit, st.floats(min_value=0.0, max_value=0.5))
def test_shrinking_a_safe_box_keeps_it_safe(
    a: float, b: float, c: float, d: float, shrink: float
) -> None:
    x0, x1 = sorted((a, b))
    y0, y1 = sorted((c, d))
    box = BBox(x0=x0, y0=y0, x1=x1, y1=y1)
    dx, dy = (x1 - x0) * shrink / 2, (y1 - y0) * shrink / 2
    inner = BBox(x0=x0 + dx, y0=y0 + dy, x1=x1 - dx, y1=y1 - dy)
    if bbox_in_zone(box, META_REELS_9X16):
        assert bbox_in_zone(inner, META_REELS_9X16)


def test_bbox_rejects_inverted_or_out_of_frame_boxes() -> None:
    with pytest.raises(ValueError, match="x0"):
        BBox(x0=0.6, y0=0.1, x1=0.5, y1=0.2)
    with pytest.raises(ValueError, match="less than or equal to 1"):
        BBox(x0=0.1, y0=0.1, x1=1.2, y1=0.2)


def test_bbox_from_pixels_clips_to_the_frame() -> None:
    box = BBox.from_pixels(-10, 50, 200, 100, width=100, height=200)
    assert box == BBox(x0=0.0, y0=0.25, x1=1.0, y1=0.5)
    assert box.height == pytest.approx(0.25)
