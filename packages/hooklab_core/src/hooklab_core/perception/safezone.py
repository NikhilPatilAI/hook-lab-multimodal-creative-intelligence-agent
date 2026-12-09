"""Platform UI safe zones: where on screen text is not covered by the app's own interface.

Source: Meta's ads guide for Reels asks advertisers to "consider leaving roughly 14% of the top, 35%
of the bottom, and 6% on each side" free of text and logos
(https://www.facebook.com/business/ads-guide/update/image/facebook-facebook-reels-overlay, checked
2026-12-09). Caveats, stated honestly in the UI:

* the guidance is written for Reels ads; Meta publishes no margins for organic Reels;
* YouTube publishes no fixed rectangle for organic Shorts, only on-screen guides while editing
  (https://support.google.com/youtube/answer/16215842).

So Hook Lab applies Meta's zone to every 9:16 video as the conservative common zone, and none to
landscape or square video.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from hooklab_core.perception.geometry import BBox

_EPS: Final = 1e-9
VERTICAL_MIN_ASPECT: Final = 1.6  # height / width; 9:16 is 1.78, 4:5 feed posts are 1.25


@dataclass(frozen=True, slots=True)
class SafeZone:
    """Margins (fractions of the frame) to keep clear of text."""

    name: str
    top: float
    bottom: float
    side: float
    source_url: str

    def as_bbox(self) -> BBox:
        return BBox(x0=self.side, y0=self.top, x1=1.0 - self.side, y1=1.0 - self.bottom)


META_REELS_9X16: Final = SafeZone(
    name="meta_reels_9x16",
    top=0.14,
    bottom=0.35,
    side=0.06,
    source_url="https://www.facebook.com/business/ads-guide/update/image/facebook-facebook-reels-overlay",
)


def zone_for(width: int, height: int) -> SafeZone | None:
    """The safe zone that applies to a video of this display size, if any."""
    if width <= 0 or height / width < VERTICAL_MIN_ASPECT:
        return None
    return META_REELS_9X16


def bbox_in_zone(box: BBox, zone: SafeZone) -> bool:
    """True when the whole box sits inside the zone."""
    return (
        box.x0 >= zone.side - _EPS
        and box.x1 <= 1.0 - zone.side + _EPS
        and box.y0 >= zone.top - _EPS
        and box.y1 <= 1.0 - zone.bottom + _EPS
    )
