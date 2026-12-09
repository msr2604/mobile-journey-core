"""Shrinking a screenshot never makes it bigger, on either path (imaging.py)."""

import io
import struct
import subprocess
from typing import Any

import pytest

from journey_core import imaging
from journey_core.imaging import png_size, shrink_to_jpeg


def header(width: int, height: int) -> bytes:
    """The start of a PNG: enough for its size to be read, nothing more."""
    return (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
            + struct.pack(">II", width, height) + b"\x08\x02\x00\x00\x00")


def test_the_size_is_read_from_the_png_header() -> None:
    assert png_size(header(100, 200)) == (100, 200)
    assert png_size(b"GIF89a" + b"\0" * 30) is None
    assert png_size(b"\x89PNG") is None


@pytest.fixture
def no_pillow(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """The Mac path: no Pillow, `sips` there, and every command it would run recorded."""
    calls: list[list[str]] = []

    def run(args: list[str], **_: Any) -> subprocess.CompletedProcess[bytes]:
        calls.append(args)
        return subprocess.CompletedProcess(args, 1)
    monkeypatch.setattr(imaging, "_has_pillow", lambda: False)
    monkeypatch.setattr(imaging.shutil, "which", lambda name: "/usr/bin/sips")
    monkeypatch.setattr(imaging.subprocess, "run", run)
    return calls


def test_a_small_picture_is_left_alone_without_pillow(no_pillow: list[list[str]]) -> None:
    # `sips -Z` would have blown a 100x200 picture up to 260x520
    assert shrink_to_jpeg(header(100, 200), 520) is None
    assert shrink_to_jpeg(header(520, 260), 520) is None
    assert no_pillow == []


def test_a_large_picture_is_handed_to_sips(no_pillow: list[list[str]]) -> None:
    shrink_to_jpeg(header(1080, 2400), 1200)
    assert len(no_pillow) == 1
    assert no_pillow[0][:3] == ["/usr/bin/sips", "-Z", "1200"]


def test_a_picture_whose_size_cannot_be_read_is_not_handed_to_sips(
        no_pillow: list[list[str]]) -> None:
    assert shrink_to_jpeg(b"not a png", 100) is None
    assert no_pillow == []


def test_with_pillow_a_small_picture_is_left_alone_too() -> None:
    image = pytest.importorskip("PIL.Image")
    out = io.BytesIO()
    image.new("RGB", (100, 200)).save(out, format="PNG")
    assert shrink_to_jpeg(out.getvalue(), 520) is None
    shrunk = shrink_to_jpeg(out.getvalue(), 50)
    assert shrunk is not None
    assert image.open(io.BytesIO(shrunk)).size == (25, 50)


def test_shrinking_off_or_failing_keeps_the_original(monkeypatch: pytest.MonkeyPatch) -> None:
    assert shrink_to_jpeg(header(1080, 2400), 0) is None
    monkeypatch.setattr(imaging, "_has_pillow", lambda: False)
    monkeypatch.setattr(imaging.shutil, "which", lambda name: None)
    assert shrink_to_jpeg(header(1080, 2400), 100) is None
