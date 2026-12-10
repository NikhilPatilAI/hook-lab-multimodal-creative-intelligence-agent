"""Near-duplicate detection across splits (spec D2): difference hashes of keyframes.

Each clip gets a 64-bit dHash per keyframe (a 9x8 grayscale thumbnail, one bit per horizontal
neighbour comparison). Two clips are near-duplicates when every keyframe pair is within
``max_distance`` bits. Only pairs that straddle two splits matter: those leak.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np
from numpy.typing import NDArray


def dhash(gray_9x8: NDArray[np.uint8] | NDArray[np.int16]) -> int:
    img = np.asarray(gray_9x8, dtype=np.int16)
    if img.shape != (8, 9):
        raise ValueError("dhash wants an 8 row by 9 column grayscale thumbnail")
    bits = (img[:, 1:] > img[:, :-1]).flatten()
    return int(sum(1 << i for i, bit in enumerate(bits) if bit))


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def cross_split_duplicates(
    hashes: Mapping[str, Sequence[int]], split: Mapping[str, str], *, max_distance: int = 6
) -> list[tuple[str, str]]:
    """Pairs (sorted ids) in different splits whose keyframes all match within the distance."""
    ids = sorted(hashes)
    pairs: list[tuple[str, str]] = []
    for i, a in enumerate(ids):
        for b in ids[i + 1 :]:
            if split[a] == split[b] or len(hashes[a]) != len(hashes[b]):
                continue
            if all(
                hamming(x, y) <= max_distance for x, y in zip(hashes[a], hashes[b], strict=True)
            ):
                pairs.append((a, b))
    return pairs
