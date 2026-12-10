"""Near-duplicate detection across frozen splits with keyframe difference hashes."""

from __future__ import annotations

import numpy as np

from hooklab_core.dataset.dedup import cross_split_duplicates, dhash, hamming


def _gradient(flip: bool = False) -> np.ndarray:
    row = np.arange(9, dtype=np.uint8) * 20
    img = np.tile(row[::-1] if flip else row, (8, 1))
    return img


def test_dhash_is_64_bits_and_stable() -> None:
    h = dhash(_gradient())
    assert 0 <= h < 2**64
    assert h == dhash(_gradient())


def test_a_mirrored_image_is_far_away() -> None:
    assert hamming(dhash(_gradient()), dhash(_gradient(flip=True))) == 64


def test_small_noise_stays_close() -> None:
    noisy = _gradient().astype(np.int16) + np.random.default_rng(0).integers(-3, 4, (8, 9))
    assert hamming(dhash(_gradient()), dhash(noisy.clip(0, 255).astype(np.uint8))) <= 4


def test_duplicates_are_reported_only_across_splits() -> None:
    a = (1, 2, 3)
    far = (2**64 - 1, 2**64 - 1, 2**64 - 1)  # 60+ bits from every hash in a
    hashes = {"x": a, "y": a, "z": a, "w": far}
    split = {"x": "train", "y": "train", "z": "test", "w": "test"}
    pairs = cross_split_duplicates(hashes, split, max_distance=6)
    assert pairs == [("x", "z"), ("y", "z")]
