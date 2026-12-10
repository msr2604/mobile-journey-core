"""Fixes from a third review: a reason that says an account IS needed, a log that cannot be
written, damaged lists, the plan-limit message, variant and checkout names, merges that
are saved, copies of blocked pages, and files read from outside a run folder."""

import json
import math
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest

from journey_core.book import Book, BookStore, JourneyOp, Origin, Status
from journey_core.book.store import read_events
from journey_core.errors import ConfigError, LLMError, PlanLimitError
from journey_core.llm.claude_code import SECRET_NAME, parse_result
from journey_core.record import Recorder, read_probe, read_tree
from journey_core.screen import Observation
from journey_core.testing import PNG, FakeClock
from journey_core.workspace import SHOT_PATH, AppSpace, RunSpace, Workspace


def add(name: str, **more: object) -> JourneyOp:
    op = JourneyOp.parse({"op": "add", "name": name, **more})
    assert op is not None
    return op


# ---- "no account needed", read the right way round -------------------------------------
@pytest.mark.parametrize(("reason", "back_in_scope"), [
    ("the app saves it without signing in", True),
    ("works as a guest", True),
    ("Cannot be done without an account", False),
    ("No, this requires an account", False),
    ("There is no way past the sign in screen", False),
    ("can't save it without signing in", False),
])
def test_only_a_reason_that_says_no_account_is_needed_puts_it_back(reason: str,
                                                                   back_in_scope: bool) -> None:
    book = Book("demo", "android", clock=FakeClock().now)
    book.apply(add("Save an article", needs_account=True), "research", Origin.RESEARCH)
    op = JourneyOp.parse({"op": "update", "id": "save-an-article", "needs_account": False,
                          "reason": reason})
    assert op is not None
    book.apply(op, "explorer", Origin.EXPLORER)
    saved = book.get("save-an-article")
    assert saved is not None
    assert (saved.status is Status.PROPOSED) is back_in_scope


# ---- the list on disk and the log agree ------------------------------------------------
def test_a_log_that_cannot_be_written_leaves_the_list_on_disk_as_it_was(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    space = AppSpace(tmp_path)
    with BookStore(space, clock=FakeClock().now) as store:
        book = store.open("demo", "android")
        book.apply(add("Search"), "research", Origin.RESEARCH)
        before = space.book.read_text(encoding="utf-8")
        real_open = Path.open

        def no_log(self: Path, *args: Any, **kwargs: Any) -> Any:
            if self == space.events:
                raise OSError("no space left on device")
            return real_open(self, *args, **kwargs)

        monkeypatch.setattr(Path, "open", no_log)
        with pytest.raises(OSError, match="no space"):
            book.apply(add("Read"), "research", Origin.RESEARCH)
        monkeypatch.undo()
        assert space.book.read_text(encoding="utf-8") == before
        assert [j.name for j in book.journeys] == ["Search"]
        book.apply(add("Read"), "research", Origin.RESEARCH)
    seqs = [e["seq"] for e in read_events(space)]
    assert seqs == sorted(set(seqs))                      # no number used twice
    assert json.loads(space.book.read_text(encoding="utf-8"))["seq"] == seqs[-1]


def test_a_list_of_another_app_is_not_opened_as_this_one(tmp_path: Path) -> None:
    space = AppSpace(tmp_path)
    with BookStore(space) as store:
        store.open("demo", "android").apply(add("Search"), "research", Origin.RESEARCH)
    store = BookStore(space)
    with pytest.raises(ConfigError, match=r"book\.json is for demo on android, not other"):
        store.open("other", "android")
    with BookStore(space) as again:                       # the failed open let go of it
        assert again.open("demo", "android").get("search") is not None


def test_the_newest_events_are_read_from_the_end_of_a_long_log(tmp_path: Path) -> None:
    space = AppSpace(tmp_path)
    space.events.parent.mkdir(parents=True, exist_ok=True)
    space.events.write_text("".join(json.dumps({"seq": n, "pad": "x" * 200}) + "\n"
                                    for n in range(1, 2001)), encoding="utf-8")
    assert [e["seq"] for e in read_events(space, limit=3)] == [1998, 1999, 2000]
    assert len(read_events(space)) == 50
    assert len(read_events(space, limit=0)) == 2000         # 0: all of them


# ---- damaged lists say so --------------------------------------------------------------
def journey(**more: Any) -> dict[str, Any]:
    return {"id": "search", "name": "Search", **more}


@pytest.mark.parametrize("damaged", [
    journey(evidence=["a page"]), journey(shots=[3]), journey(name=7), journey(goal=["x"]),
    journey(evidence="a page"), {"id": "search", "name": ""},
])
def test_a_damaged_journey_is_said_plainly_when_the_list_is_read(damaged: dict[str, Any]
                                                                  ) -> None:
    raw = {"app": "demo", "platform": "android", "journeys": [damaged]}
    with pytest.raises(ConfigError, match="journey search in this list cannot be read"):
        Book.from_dict(raw)


def test_two_journeys_with_one_id_are_refused() -> None:
    raw = {"app": "demo", "platform": "android", "journeys": [journey(), journey()]}
    with pytest.raises(ConfigError, match="journey search is in this list twice"):
        Book.from_dict(raw)


@pytest.mark.parametrize("importance", [math.nan, math.inf, True, "high"])
def test_an_importance_that_is_not_a_number_counts_as_none(importance: object) -> None:
    raw = {"app": "demo", "platform": "android",
           "journeys": [journey(importance=importance)]}
    assert Book.from_dict(raw).journeys[0].importance == 0.0


# ---- the plan's limit ------------------------------------------------------------------
def done(stdout: str, code: int = 0) -> "subprocess.CompletedProcess[str]":
    return subprocess.CompletedProcess(["claude"], code, stdout, "")


def test_a_limit_printed_as_plain_text_stops_the_run() -> None:
    with pytest.raises(PlanLimitError):
        parse_result(done("Claude usage limit reached. Your limit will reset at 5pm.", 1))


def test_an_answer_about_an_apps_limit_is_an_answer() -> None:
    text = 'The app says "Download limit reached" after 3 tries. {"answer": "ok"}'
    data, _ = parse_result(done(json.dumps({"type": "result", "result": text})))
    assert data == {"answer": "ok"}
    with pytest.raises(LLMError) as err:                  # no JSON and no limit: retried
        parse_result(done(json.dumps({"type": "result", "result": "not json"})))
    assert not isinstance(err.value, PlanLimitError)


@pytest.mark.parametrize(("name", "secret"), [
    ("PGPASSWORD", True), ("SECRETKEY", True), ("MYAPP_TOKEN", True), ("APIKEY", True),
    ("MONKEY_BUSINESS", False), ("TOKENIZERS_PARALLELISM", False), ("PATH", False),
])
def test_secret_names_run_together_are_kept_from_the_model_call(name: str,
                                                                secret: bool) -> None:
    assert bool(SECRET_NAME.search(name)) is secret


# ---- names of files and folders --------------------------------------------------------
def test_every_variant_screenshot_can_be_served(tmp_path: Path) -> None:
    recorder = Recorder(RunSpace(tmp_path / "demo/android/runs/r1"))
    obs = Observation(png=PNG, elements=(), foreground="com.example", size=(1080, 2400))
    for name in ("font=1.3x", "Dark", "200%", "language=fr-CA"):
        shot = recorder.save_variant(1, name, obs)["shot"]
        assert re.fullmatch(SHOT_PATH, f"demo/android/runs/r1/{shot}"), shot
    assert re.match(SHOT_PATH, "demo/android/runs/r1/shots/1.png\n") is None


def test_a_checkout_folder_leaves_out_a_query_and_stays_in_sources() -> None:
    home = Workspace(Path("/home"))
    assert (home.checkout("https://github.com/o/r/?tab=readme#top")
            == home.checkout("https://github.com/o/r.git")
            == Path("/home/sources/github.com_o_r"))
    for bad in ("..", "x.org/../..", "/"):
        assert home.checkout(bad).parent == Path("/home/sources")


def test_a_file_named_outside_the_run_folder_is_not_read(tmp_path: Path) -> None:
    (tmp_path / "secret.json").write_text('{"a": 1}', encoding="utf-8")
    space = RunSpace(tmp_path / "runs" / "r1")
    recorder = Recorder(space)
    assert read_probe(space, "../../secret.json") == {}
    assert read_tree(space, "../../secret.json") is None
    assert read_probe(space, str(tmp_path / "secret.json")) == {}
    with pytest.raises(FileNotFoundError):
        recorder.read_shot("../../secret.json")


# ---- merging duplicates is saved -------------------------------------------------------
def test_merging_a_duplicate_is_saved_at_once(tmp_path: Path) -> None:
    space = AppSpace(tmp_path)
    with BookStore(space, clock=FakeClock().now) as store:
        book = store.open("demo", "android")
        book.apply(add("Search", sources=[{"url": "https://a.org", "quote": "q"}]),
                   "research", Origin.RESEARCH)
        book.apply(add("Find an article", sources=[{"url": "https://b.org", "quote": "r"}]),
                   "research", Origin.RESEARCH)
        assert book.absorb("search", "find-an-article")
        assert not book.absorb("search", "find-an-article")   # nothing new: no event
    saved = json.loads(space.book.read_text(encoding="utf-8"))
    search = next(j for j in saved["journeys"] if j["id"] == "search")
    assert {e["source"] for e in search["evidence"]} == {"https://a.org", "https://b.org"}
    assert read_events(space)[-1]["data"] == {"absorbed": "find-an-article"}
