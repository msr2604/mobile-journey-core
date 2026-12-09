"""Fixes from the second review: ids matched whole, GitHub's short form, the account scope,
one page cited for two quotes, a failed save, run folders, and the book's untested parts."""

import json
import re
import threading
from pathlib import Path
from typing import Any

import pytest

from journey_core import files
from journey_core.book import Book, BookStore, Checked, JourneyOp, Origin, Status
from journey_core.book.model import Journey
from journey_core.catalog import parse_catalog
from journey_core.errors import ConfigError
from journey_core.record import RUN_SCHEMA, Recorder, RunRecord
from journey_core.testing import FakeClock
from journey_core.workspace import SHOT_PATH, AppSpace, RunSpace, folder_name


def op(raw: dict[str, Any]) -> JourneyOp:
    parsed = JourneyOp.parse(raw)
    assert parsed is not None
    return parsed


def page(url: str, quote: str = "") -> dict[str, str]:
    return {"url": url, "quote": quote, "page_date": "", "platform": ""}


@pytest.fixture
def book() -> Book:
    return Book("demo", "android", clock=FakeClock().now)


def catalog(**fields: str) -> str:
    rows = {"id": '"demo"', "name": '"Demo"', "android_package": '"com.example.demo"', **fields}
    return "[[app]]\n" + "".join(f"{k} = {v}\n" for k, v in rows.items())


# ---- ids and packages are matched whole -----------------------------------------------
@pytest.mark.parametrize(("field", "value"), [
    ("id", '"demo\\n"'), ("android_package", '"com.a.b\\n"'),
    ("android_package", '"com.café.app"'), ("ios_bundle", '"org.демо.app"')])
def test_a_trailing_newline_or_a_non_ascii_letter_is_refused(field: str, value: str) -> None:
    with pytest.raises(ConfigError):
        parse_catalog(catalog(**{field: value}), own=True, where="apps.toml")


def test_ordinary_ids_and_packages_still_pass() -> None:
    (app,) = parse_catalog(catalog(ios_bundle='"org.example.Demo_2"'), own=True, where="t")
    assert app.id == "demo"


# ---- GitHub's short form names github.com ---------------------------------------------
def test_owner_slash_name_is_a_github_host_for_research_to_keep_off() -> None:
    (app,) = parse_catalog(catalog(android_repo='"acme/app"'), own=True, where="t")
    assert app.source_hosts() == ("github.com",)
    (both,) = parse_catalog(catalog(android_repo='"acme/app"',
                                    ios_repo='"https://gitlab.com/acme/ios"'), own=True, where="t")
    assert both.source_hosts() == ("github.com", "gitlab.com")


# ---- the account scope -----------------------------------------------------------------
@pytest.mark.parametrize("reason", ["shows the account name at the top",
                                    "the account page has a settings link",
                                    "sign in button is on the menu"])
def test_a_reason_that_only_mentions_an_account_keeps_the_journey_out(
        book: Book, reason: str) -> None:
    book.apply(op({"op": "add", "name": "Sync lists", "needs_account": True}),
               "research", Origin.RESEARCH)
    book.apply(op({"op": "update", "id": "sync-lists", "needs_account": False,
                   "reason": reason}), "research", Origin.RESEARCH)
    synced = book.get("sync-lists")
    assert synced is not None
    assert (synced.needs_account, synced.status) == (True, Status.OUT_OF_SCOPE)


@pytest.mark.parametrize("reason", ["can be done without an account",
                                    "no account needed to save",
                                    "an account is optional for this",
                                    "works as a guest", "signing in is not required"])
def test_a_reason_that_says_no_account_is_needed_brings_it_back(
        book: Book, reason: str) -> None:
    book.apply(op({"op": "add", "name": "Sync lists", "needs_account": True}),
               "research", Origin.RESEARCH)
    book.apply(op({"op": "update", "id": "sync-lists", "needs_account": False,
                   "reason": reason}), "research", Origin.RESEARCH)
    synced = book.get("sync-lists")
    assert synced is not None
    assert synced.status is Status.PROPOSED


# ---- one page, two quotes --------------------------------------------------------------
def test_a_page_cited_for_two_quotes_keeps_both(book: Book) -> None:
    book.apply(op({"op": "add", "name": "Search",
                   "sources": [page("https://help.demo.org", "type a word")]}),
               "research", Origin.RESEARCH)
    book.apply(op({"op": "update", "id": "search", "reason": "more",
                   "sources": [page("https://help.demo.org", "results show as you type"),
                               page("https://help.demo.org", "type a word")]}),
               "research", Origin.RESEARCH)
    found = book.get("search")
    assert found is not None
    assert [e.quote for e in found.evidence] == ["type a word", "results show as you type"]
    book.set_checks("search", {("https://help.demo.org", "type a word"): Checked.FOUND,
                               ("https://help.demo.org", "results show as you type"):
                                   Checked.NOT_FOUND}, "research")
    checked = book.get("search")
    assert checked is not None
    assert [e.checked for e in checked.evidence] == [Checked.FOUND, Checked.NOT_FOUND]


def test_a_page_cited_without_a_quote_takes_the_first_one(book: Book) -> None:
    book.apply(op({"op": "add", "name": "Search", "sources": ["https://help.demo.org"]}),
               "research", Origin.RESEARCH)
    book.apply(op({"op": "update", "id": "search", "reason": "quote",
                   "sources": [page("https://help.demo.org", "type a word"),
                               page("https://help.demo.org")]}),
               "research", Origin.RESEARCH)
    found = book.get("search")
    assert found is not None
    assert [(e.source, e.quote) for e in found.evidence] == [
        ("https://help.demo.org", "type a word")]


# ---- the book's other changes ----------------------------------------------------------
def test_a_sighting_is_kept_once(book: Book) -> None:
    book.apply(op({"op": "add", "name": "Search"}), "research", Origin.RESEARCH)
    assert book.mark_seen("search", "r2:help")
    assert not book.mark_seen("search", "r2:help")
    assert not book.mark_seen("search", "")
    assert not book.mark_seen("nope", "r3")
    found = book.get("search")
    assert found is not None
    assert "r2:help" in found.seen_by


def test_a_duplicate_hands_over_its_sightings_and_sources(book: Book) -> None:
    book.apply(op({"op": "add", "name": "Search", "sources": [page("https://a.org", "x")]}),
               "research", Origin.RESEARCH, sighting="r1")
    book.apply(op({"op": "add", "name": "Find things", "sources": [page("https://b.org", "y")]}),
               "research", Origin.RESEARCH, sighting="r2")
    assert book.absorb("search", "find-things")
    assert not book.absorb("search", "search")
    assert not book.absorb("search", "nope")
    kept = book.get("search")
    assert kept is not None
    assert set(kept.seen_by) >= {"r1", "r2"}
    assert [e.source for e in kept.evidence] == ["https://a.org", "https://b.org"]


def test_a_quote_not_on_its_page_is_fixed_or_dropped(book: Book) -> None:
    book.apply(op({"op": "add", "name": "Search",
                   "sources": [page("https://a.org", "wrong"), page("https://b.org", "gone")]}),
               "research", Origin.RESEARCH)
    event = book.fix_quote("search", "https://a.org", "wrong", "right", Checked.FOUND, "research")
    assert event is not None
    assert event.data["quote"] == "fixed"
    dropped = book.fix_quote("search", "https://b.org", "gone", None, Checked.NOT_FOUND,
                             "research")
    assert dropped is not None
    assert dropped.data["quote"] == "dropped"
    found = book.get("search")
    assert found is not None
    assert [(e.quote, e.checked) for e in found.evidence] == [("right", Checked.FOUND)]
    assert book.fix_quote("search", "https://a.org", "never cited", None, Checked.FOUND,
                          "research") is None
    assert book.fix_quote("nope", "https://a.org", "right", None, Checked.FOUND, "r") is None
    assert book.set_checks("nope", {}, "research") is None
    assert book.set_checks("search", {}, "research") is None          # nothing changed


# ---- a failed save ---------------------------------------------------------------------
def test_a_save_that_fails_leaves_the_book_as_it_is_on_disk() -> None:
    fail = {"now": False}

    def sink(_: Book, __: object) -> None:
        if fail["now"]:
            raise OSError("no space left on device")

    book = Book("demo", "android", clock=FakeClock().now, sink=sink)
    book.apply(op({"op": "add", "name": "Search"}), "research", Origin.RESEARCH)
    before = book.to_dict()
    fail["now"] = True
    with pytest.raises(OSError, match="no space left"):
        book.apply(op({"op": "add", "name": "Share"}), "research", Origin.RESEARCH)
    with pytest.raises(OSError, match="no space left"):
        book.apply(op({"op": "update", "id": "search", "goal": "find a page", "reason": "r"}),
                   "research", Origin.RESEARCH)
    with pytest.raises(OSError, match="no space left"):
        book.set_phase("walking")
    after = book.to_dict()
    assert {k: v for k, v in after.items() if k != "updated_at"} == \
        {k: v for k, v in before.items() if k != "updated_at"}
    fail["now"] = False                  # the next change is numbered after the last saved
    event = book.apply(op({"op": "add", "name": "Share"}), "research", Origin.RESEARCH)
    assert event is not None
    assert event.seq == before["seq"] + 1


@pytest.mark.parametrize(("field", "value"), [("steps", "abc"), ("seen_by", "r1"),
                                              ("steps", [1, 2])])
def test_a_saved_list_that_is_not_a_list_of_texts_is_damage(field: str, value: Any) -> None:
    with pytest.raises(TypeError, match=field):
        Journey.from_dict({"id": "a", "name": "A", field: value})


def test_a_second_store_on_the_same_app_is_refused(tmp_path: Path) -> None:
    space = AppSpace(tmp_path)
    with BookStore(space) as first:
        first.open("demo", "android")
        with pytest.raises(ConfigError, match="already working on this app"):
            BookStore(space).open("demo", "android")
    with BookStore(space) as again:                   # free once the first is closed
        again.open("demo", "android")


# ---- files -----------------------------------------------------------------------------
def test_the_umask_is_read_once_so_no_thread_sees_it_cleared(tmp_path: Path) -> None:
    files._UMASK.clear()
    seen: list[int] = []
    threads = [threading.Thread(target=lambda: seen.append(files._umask())) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(set(seen)) == 1
    files.write_json(tmp_path / "a.json", {"a": 1})
    assert json.loads((tmp_path / "a.json").read_text(encoding="utf-8")) == {"a": 1}


# ---- run folders -----------------------------------------------------------------------
def test_run_json_says_its_layout_and_reads_back(tmp_path: Path) -> None:
    space = RunSpace(tmp_path / "runs" / "r1")
    record = RunRecord(run_id="r1", app="demo", platform="android", model="m", effort="low",
                       prompt_version="1", device="emulator-5554")
    Recorder(space).save_run(record)
    saved = json.loads(space.meta.read_text(encoding="utf-8"))
    assert saved["schema"] == RUN_SCHEMA
    assert RunRecord.from_dict({**saved, "added_later": 1}) == record


def test_a_run_named_with_a_dot_has_its_screenshots_served() -> None:
    run = folder_name("2026-12-09.retry", "run")
    assert run == "2026-12-09.retry"
    match = re.fullmatch(SHOT_PATH, f"demo/android/runs/{run}/shots/1.png")
    assert match is not None
    assert match.group(4) == run
    assert re.fullmatch(SHOT_PATH, "demo/android/runs/../shots/1.png") is None
    assert re.fullmatch(SHOT_PATH, "demo/android/runs/.hidden/shots/1.png") is None
    assert folder_name(".hidden", "run") == "hidden"
