"""What a run leaves behind: screenshots, the step log, the run record, and reading them back."""

import json
import struct
import zlib
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pytest

from journey_core.record import (
    RUN_SCHEMA,
    THUMB_SIDE,
    Recorder,
    RunRecord,
    Step,
    read_probe,
    read_steps,
    read_tree,
    screen_reads,
    step_reads,
)
from journey_core.screen import Observation, screen_to_dict
from journey_core.testing import PNG, el
from journey_core.workspace import RunSpace


def png(width: int, height: int) -> bytes:
    """A real, plain grey PNG of the given size (standard library only)."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    rows = b"".join(b"\0" + b"\x80" * width for _ in range(height))
    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def step(seq: int, **more: Any) -> Step:
    fields: dict[str, Any] = {
        "seq": seq, "at": f"2026-01-01T00:00:{seq:02d}Z", "journey_id": "search",
        "screen": "Home", "showing": ("MainActivity",), "thinking": "tap search",
        "action": "tap Search", "outcome": "ok", "done": False,
        "shot": f"shots/{seq:04d}.png", "signature": "abc123", **more}
    return Step(**fields)


def look() -> Observation:
    return Observation(png=PNG, elements=(el(0, "Search", resource_id="org.x:id/search"),
                                          el(1, "Café")),
                       foreground="org.x", size=(1080, 2400), units_per_pixel=0.38)


@pytest.fixture
def space(tmp_path: Path) -> RunSpace:
    return RunSpace(tmp_path / "run-1")


@pytest.fixture
def recorder(space: RunSpace) -> Recorder:
    return Recorder(space)


# ---- writing a run folder --------------------------------------------------------------

def test_a_recorder_makes_the_shots_folder(space: RunSpace) -> None:
    Recorder(space)
    assert space.shots.is_dir()
    Recorder(space)                               # and again, over a folder already there


def test_a_screenshot_that_cannot_be_shrunk_is_saved_without_a_thumbnail(
        recorder: Recorder, space: RunSpace) -> None:
    broken = b"\x89PNG\r\n\x1a\n" + b"\0" * 16      # a PNG's first bytes, then nothing
    assert recorder.save_shot(7, broken) == ("shots/0007.png", "")
    assert (space.root / "shots/0007.png").read_bytes() == broken
    assert not space.thumbs.exists()


def test_a_large_screenshot_gets_a_small_jpeg_copy(recorder: Recorder, space: RunSpace) -> None:
    big = png(THUMB_SIDE * 2, 40)
    shot, thumb = recorder.save_shot(1, big)
    assert (shot, thumb) == ("shots/0001.png", "thumbs/0001.jpg")
    assert (space.root / thumb).read_bytes()[:2] == b"\xff\xd8"      # a JPEG
    assert recorder.read_shot(shot) == big


def test_a_screenshot_already_small_needs_no_thumbnail(recorder: Recorder) -> None:
    assert recorder.save_shot(2, png(20, 20)) == ("shots/0002.png", "")


def test_a_saved_tree_reads_back_as_the_same_screen_without_its_picture(
        recorder: Recorder, space: RunSpace) -> None:
    obs = look()
    name = recorder.save_tree(3, obs)
    assert name == "shots/0003.json"
    back = read_tree(space, name)
    assert back is not None
    assert back.png == b""
    assert back.elements == obs.elements
    assert (back.foreground, back.size, back.units_per_pixel) == ("org.x", (1080, 2400), 0.38)
    assert "Café" in (space.root / name).read_text(encoding="utf-8")   # kept as written


def test_a_variant_is_saved_beside_the_step_under_a_safe_name(
        recorder: Recorder, space: RunSpace) -> None:
    saved = recorder.save_variant(4, "language=fr", look(), same=False, frame="f00d")
    assert saved == {"shot": "shots/0004.language-fr.png", "tree": "shots/0004.language-fr.json",
                     "same": False, "frame": "f00d"}
    assert (space.root / saved["shot"]).read_bytes() == PNG
    assert read_tree(space, saved["tree"]) == read_tree(space, recorder.save_tree(4, look()))


@pytest.mark.parametrize(("name", "slug"), [("dark", "dark"), ("large text/200%", "large-text-200"),
                                            ("../../etc", "etc"), ("font_1.3", "font_1-3"),
                                            ("font=1.3x", "font-1-3x"), ("200%", "v-200")])
def test_a_variant_name_cannot_leave_the_shots_folder(recorder: Recorder, name: str,
                                                      slug: str) -> None:
    saved = recorder.save_variant(1, name, look())
    assert saved["shot"] == f"shots/0001.{slug}.png"
    assert saved["same"] is True
    assert saved["frame"] == ""
    assert "/" not in saved["shot"].removeprefix("shots/")


def test_a_saved_probe_reads_back(recorder: Recorder, space: RunSpace) -> None:
    found = {"contrast": [{"index": 1, "ratio": 2.1}], "note": "ünïcode"}
    name = recorder.save_probe(5, found)
    assert name == "shots/0005.probe.json"
    assert read_probe(space, name) == found


def test_logged_steps_read_back_in_order_with_lists_for_tuples(
        recorder: Recorder, space: RunSpace) -> None:
    first = step(1, reads=(0.5, 0.7), variants={"dark": {"shot": "x", "same": True}})
    second = step(2, done=True, thinking="naïve café ☕", target=3, kind="tap")
    recorder.log_step(first)
    recorder.log_step(second)
    steps = read_steps(space)
    assert [s["seq"] for s in steps] == [1, 2]
    assert steps[0] == json.loads(json.dumps(asdict(first)))
    assert steps[0]["showing"] == ["MainActivity"]
    assert steps[1]["thinking"] == "naïve café ☕"
    assert steps[1]["done"] is True


def test_a_step_has_safe_defaults_for_everything_added_later() -> None:
    s = step(1)
    assert (s.thumb, s.probe, s.tree, s.kind, s.text, s.direction, s.screen_kind) == ("",) * 7
    assert (s.target, s.relooks, s.tokens_in, s.tokens_out) == (-1, 0, 0, 0)
    assert s.settled is True
    assert not s.fresh_start
    assert not s.reopened
    assert not s.replayed
    assert not s.submit
    assert s.reads == ()
    assert s.variants == {}
    assert step(2).variants is not s.variants


def test_the_run_record_is_saved_as_run_json(recorder: Recorder, space: RunSpace) -> None:
    record = RunRecord(run_id="r1", app="wikipedia", platform="android", model="m",
                       effort="low", prompt_version="7", device="emulator-5554",
                       moves=12, extra={"note": "first"})
    recorder.save_run(record)
    saved = json.loads(space.meta.read_text(encoding="utf-8"))
    assert saved == {"schema": RUN_SCHEMA, **asdict(record)}   # the layout's version
    assert RunRecord.from_dict(saved) == record
    assert (saved["app_version"], saved["stopped"]) == ("", "")


def test_a_whole_run_folder_round_trips(recorder: Recorder, space: RunSpace) -> None:
    shot, _ = recorder.save_shot(1, PNG)
    tree = recorder.save_tree(1, look())
    probe = recorder.save_probe(1, {"ok": True})
    recorder.log_step(step(1, shot=shot, tree=tree, probe=probe, reads=(0.4,)))
    recorder.save_run(RunRecord("r1", "demo", "android", "m", "low", "1", "dev"))
    (s,) = read_steps(space)
    assert recorder.read_shot(s["shot"]) == PNG
    loaded = read_tree(space, s["tree"])
    assert loaded is not None
    assert loaded.elements == look().elements
    assert read_probe(space, s["probe"]) == {"ok": True}
    assert step_reads([s]) == [0.4]


# ---- reading the step log --------------------------------------------------------------

def test_a_run_without_a_step_log_has_no_steps(space: RunSpace) -> None:
    assert read_steps(space) == []


def test_a_half_written_last_line_is_skipped(recorder: Recorder, space: RunSpace) -> None:
    recorder.log_step(step(1))
    with space.steps.open("a", encoding="utf-8") as f:
        f.write('{"seq": 2, "thinking": "half')
    assert [s["seq"] for s in read_steps(space)] == [1]


def test_blank_and_broken_lines_in_the_middle_are_skipped(space: RunSpace) -> None:
    space.root.mkdir(parents=True)
    space.steps.write_text('{"seq": 1}\n\nnot json\n{"seq": 3}\n', encoding="utf-8")
    assert read_steps(space) == [{"seq": 1}, {"seq": 3}]


def test_a_last_line_cut_inside_a_character_is_skipped(recorder: Recorder,
                                                        space: RunSpace) -> None:
    recorder.log_step(step(1))
    with space.steps.open("ab") as f:
        f.write(b'{"seq": 2, "thinking": "caf' + "é".encode()[:1])
    assert [s["seq"] for s in read_steps(space)] == [1]


def test_a_line_that_is_not_an_object_is_not_a_step(space: RunSpace) -> None:
    space.root.mkdir(parents=True)
    space.steps.write_text('{"seq": 1}\n5\n[1]\n', encoding="utf-8")
    assert read_steps(space) == [{"seq": 1}]


# ---- reading trees and probes back -----------------------------------------------------

def test_no_tree_file_is_no_screen(space: RunSpace) -> None:
    assert read_tree(space, "") is None
    assert read_tree(space, "shots/0009.json") is None


@pytest.mark.parametrize("text", ["{not json", '{"size": [1]}', '{"size": 5}',
                                  '{"elements": [{"index": 0}]}',
                                  '{"elements": [{"index": 0, "cls": "B", "bounds": 3}]}'])
def test_a_damaged_tree_is_a_screen_that_was_not_saved(space: RunSpace, text: str) -> None:
    (space.root / "shots").mkdir(parents=True)
    (space.root / "shots/t.json").write_text(text, encoding="utf-8")
    assert read_tree(space, "shots/t.json") is None


def test_an_unreadable_tree_is_a_screen_that_was_not_saved(space: RunSpace) -> None:
    (space.root / "shots/t.json").mkdir(parents=True)                  # a folder, not a file
    assert read_tree(space, "shots/t.json") is None
    (space.root / "bad.json").write_bytes(b"\xff\xfe{")
    assert read_tree(space, "bad.json") is None


@pytest.mark.parametrize("text", ["[]", "null", '"x"', '{"elements": [1]}'])
def test_a_tree_that_is_not_a_screen_object_is_no_screen(space: RunSpace, text: str) -> None:
    space.root.mkdir(parents=True)
    (space.root / "t.json").write_text(text, encoding="utf-8")
    assert read_tree(space, "t.json") is None


def test_a_tree_saved_by_hand_in_the_saved_format_reads_back(space: RunSpace) -> None:
    space.root.mkdir(parents=True)
    (space.root / "t.json").write_text(json.dumps(screen_to_dict(look())), encoding="utf-8")
    loaded = read_tree(space, "t.json")
    assert loaded is not None
    assert loaded.elements[1].label == "Café"


def test_no_probe_file_means_the_probes_did_not_run(space: RunSpace) -> None:
    assert read_probe(space, "") == {}
    assert read_probe(space, "shots/0001.probe.json") == {}


@pytest.mark.parametrize("text", ["{broken", "[1, 2]", "null", "42", '"text"'])
def test_a_damaged_or_non_object_probe_reads_as_not_run(space: RunSpace, text: str) -> None:
    space.root.mkdir(parents=True)
    (space.root / "p.json").write_text(text, encoding="utf-8")
    assert read_probe(space, "p.json") == {}


def test_an_unreadable_probe_reads_as_not_run(space: RunSpace) -> None:
    (space.root / "p.json").mkdir(parents=True)
    assert read_probe(space, "p.json") == {}
    (space.root / "bytes.json").write_bytes(b"\xff\xfe{")
    assert read_probe(space, "bytes.json") == {}


# ---- how long the screen took to read --------------------------------------------------

def test_no_timed_reads_have_no_figure() -> None:
    assert screen_reads([]) is None
    assert screen_reads(iter(())) is None


def test_one_read_is_its_own_median_and_slowest() -> None:
    assert screen_reads([1.234]) == {"median_s": 1.23, "p90_s": 1.234, "reads": 1}


def test_the_slowest_one_in_ten_is_the_ninth_of_ten_reads() -> None:
    reads = [10.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0]
    assert screen_reads(reads) == {"median_s": 5.5, "p90_s": 9.0, "reads": 10}


def test_reads_may_be_given_as_any_numbers_in_any_order() -> None:
    figure = screen_reads(x for x in (3, 1, 2))
    assert figure == {"median_s": 2.0, "p90_s": 3.0, "reads": 3}


def test_step_reads_gathers_every_read_of_every_step() -> None:
    steps: list[dict[str, Any]] = [{"reads": [0.5, 0.25]}, {"seq": 2}, {"reads": None},
                                   {"reads": []}, {"reads": [1]}]
    assert step_reads(steps) == [0.5, 0.25, 1.0]
    assert step_reads([]) == []


def test_step_reads_of_an_old_run_feed_screen_reads_as_none() -> None:
    assert screen_reads(step_reads([{"seq": 1}, {"seq": 2}])) is None
