"""SnapUGC subset logic: label parsing, frozen splits, sampling and the download guard."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from hooklab_core.dataset.snapugc import (
    ALLOWED_HOSTS,
    LabelRow,
    LabelsError,
    allowed_url,
    read_labels,
    sample_order,
    split_of,
)

HEADER = "Id,Title,Description,Download_link,ECR\n"
URL = "https://cf-st.sc-cdn.net/d/abc.1034.IRZXSOY?mo=x"


def _write(tmp_path: Path, body: str, header: str = HEADER) -> Path:
    path = tmp_path / "train_data.csv"
    path.write_text(header + body, encoding="utf-8")
    return path


def test_read_labels_parses_rows_and_keeps_text(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        f'5902367b4d7d4c38fe4638593ddea7ee,"cricket, yaar",,{URL},0.25\n'
        f"9be2d4d5e8d4bfd1f5ce59f51d7d96dd,,desc,{URL},1.0\n",
    )
    rows = read_labels(path)
    assert rows[0] == LabelRow(
        id="5902367b4d7d4c38fe4638593ddea7ee",
        title="cricket, yaar",
        description="",
        url=URL,
        ecr=0.25,
    )
    assert rows[1].ecr == 1.0


def test_read_labels_without_ecr_gives_none(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        f"66068e9a4c47ce2f2918b8560223a2de,t,d,{URL}\n",
        "Id,Title,Description,Download_link\n",
    )
    assert read_labels(path)[0].ecr is None


@pytest.mark.parametrize(
    "line",
    [
        f"not-a-hex-id,t,d,{URL},0.5\n",
        f"5902367b4d7d4c38fe4638593ddea7ee,t,d,{URL},1.5\n",
        f"5902367b4d7d4c38fe4638593ddea7ee,t,d,{URL},nan\n",
        "5902367b4d7d4c38fe4638593ddea7ee,t,d,http://evil.example/x.mp4,0.5\n",
    ],
)
def test_read_labels_rejects_bad_rows_with_the_line_number(tmp_path: Path, line: str) -> None:
    path = _write(tmp_path, line)
    with pytest.raises(LabelsError, match="line 2"):
        read_labels(path)


def test_read_labels_rejects_a_duplicate_id(tmp_path: Path) -> None:
    row = f"5902367b4d7d4c38fe4638593ddea7ee,t,d,{URL},0.5\n"
    with pytest.raises(LabelsError, match="duplicate"):
        read_labels(_write(tmp_path, row + row))


def test_only_https_snap_cdn_urls_are_allowed() -> None:
    assert allowed_url(URL)
    assert allowed_url("https://bolt-gcdn.sc-cdn.net/y/x.1034?mo=1")
    assert not allowed_url("http://cf-st.sc-cdn.net/d/x")
    assert not allowed_url("https://sc-cdn.net.evil.example/x")
    assert not allowed_url("file:///etc/passwd")
    assert "cf-st.sc-cdn.net" in ALLOWED_HOSTS


@given(st.text(alphabet="0123456789abcdef", min_size=32, max_size=32))
def test_split_is_a_pure_function_of_the_id(video_id: str) -> None:
    assert split_of(video_id) == split_of(video_id)
    assert split_of(video_id) in {"train", "val", "test"}


def test_split_proportions_are_about_70_15_15() -> None:
    ids = [f"{i:032x}" for i in range(20_000)]
    counts = Counter(split_of(i) for i in ids)
    assert counts["train"] / 20_000 == pytest.approx(0.70, abs=0.02)
    assert counts["val"] / 20_000 == pytest.approx(0.15, abs=0.02)
    assert counts["test"] / 20_000 == pytest.approx(0.15, abs=0.02)


def test_sample_order_is_seeded_and_a_permutation() -> None:
    ids = [f"{i:032x}" for i in range(100)]
    first = sample_order(ids, seed=7)
    assert first == sample_order(ids, seed=7)
    assert first != sample_order(ids, seed=8)
    assert sorted(first) == sorted(ids)
