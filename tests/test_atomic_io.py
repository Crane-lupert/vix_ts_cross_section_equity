"""Tests for atomic_io."""
from __future__ import annotations

import json
from pathlib import Path

from vix_ts_cross_section_equity.atomic_io import atomic_write_bytes, atomic_write_json, sha256_of_file


def test_atomic_write_json_roundtrip(tmp_path: Path) -> None:
    p = tmp_path / "x.json"
    obj = {"a": 1, "b": [1, 2, 3], "c": "x"}
    sha = atomic_write_json(p, obj)
    assert p.exists()
    assert json.loads(p.read_text(encoding="utf-8")) == obj
    assert len(sha) == 64


def test_atomic_write_bytes_creates_parent(tmp_path: Path) -> None:
    p = tmp_path / "deep" / "nest" / "out.bin"
    sha = atomic_write_bytes(p, b"hello")
    assert p.exists() and p.read_bytes() == b"hello"
    assert sha == sha256_of_file(p)


def test_atomic_write_overwrites(tmp_path: Path) -> None:
    p = tmp_path / "y.json"
    atomic_write_json(p, {"v": 1})
    atomic_write_json(p, {"v": 2})
    assert json.loads(p.read_text())["v"] == 2


def test_atomic_write_no_partial_on_existing(tmp_path: Path) -> None:
    p = tmp_path / "z.json"
    atomic_write_json(p, {"x": "old"})
    # only the final replace should publish — no .tmp leftover
    atomic_write_json(p, {"x": "new"})
    leftovers = [x for x in tmp_path.iterdir() if x.name.startswith("z.json.")]
    assert leftovers == []
