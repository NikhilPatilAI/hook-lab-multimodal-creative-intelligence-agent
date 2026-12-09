# ADR 0002: Our own shot cut detector instead of PySceneDetect

* Status: accepted
* Date: 2026-12-09

## Context

The spec lists scene cuts as a perception stage and names no library. PySceneDetect is the usual choice, but its latest release (0.7.4, PyPI, checked 2026-12-09) requires the full `opencv-python` package unconditionally, which conflicts with `opencv-python-headless` (two OpenCV builds in one environment shadow each other's `cv2`). We already decode every frame at low resolution for motion, brightness and colourfulness, so a cut detector costs almost nothing extra if it reads the same stream.

## Decision

* `perception/cuts.py` computes a soft binned HSV histogram per low resolution frame (hue 32 bins, circular; saturation 16; value 16), and the half L1 distance between consecutive frames.
* A cut fires when the distance is at least `CUT_MIN_DISTANCE` (0.25) and at least `CUT_RATIO` (2.5) times the median distance of the 15 frames on either side, with at least 0.25 s since the last cut. The local median makes busy footage (fast motion, flashing light) raise its own bar instead of producing a cut per frame.
* Soft binning (each value split linearly between its two nearest bins) keeps slow fades and gradients from crossing bin edges all at once; with hard bins a smooth fade can move a whole histogram mass across one edge and read as a cut.

## Consequences

* No second OpenCV build and no extra dependency; the detector is about 60 lines, fully unit tested (static shot, hard cut, fade, minimum gap, busy footage, invariants).
* It detects hard cuts only. Dissolves and wipes longer than a few frames are not reported as cuts; this matches what the hook features need (cut count in the first 5 seconds) and is stated in the timeline docs.
* Thresholds were set on synthetic fixtures. They are re-checked on real creator videos when the SnapUGC subset arrives (M3); any change bumps `visual.VERSION` so cached results are recomputed.
