"""The folder layout (workspace.py): every path stays inside the app's own folder."""

from pathlib import Path

import pytest

from journey_core.errors import ConfigError
from journey_core.workspace import AppSpace, Workspace, folder_name

APP = AppSpace(Path("/home/apps/demo/android"))


def test_the_layout_of_one_app() -> None:
    assert APP.book == APP.root / "book.json"
    assert APP.events == APP.root / "events.jsonl"
    assert APP.run("20261208-1").steps == APP.root / "runs" / "20261208-1" / "steps.jsonl"
    assert APP.walk("language=fr").root == APP.root / "walks" / "language-fr"
    assert APP.captures.root == APP.root / "walks" / "capture"


@pytest.mark.parametrize("name", ["..", ".", "...", "", "///", " ", "../..", ".-."])
def test_a_walk_or_run_named_only_by_dots_is_refused(name: str) -> None:
    # ".." would point the scratch walk at the app's own folder, and its own journey
    # list at the real one
    with pytest.raises(ConfigError, match="cannot name"):
        APP.walk(name)
    with pytest.raises(ConfigError, match="cannot name"):
        APP.run(name)


@pytest.mark.parametrize("name", ["../evil", "a/../../b", "x/y", ".hidden"])
def test_a_name_with_slashes_stays_one_folder_inside(name: str) -> None:
    for space in (APP.walk(name), APP.run(name).root):
        root = space.root if isinstance(space, AppSpace) else space
        assert root.parent in (APP.root / "walks", APP.root / "runs")
        assert "/" not in folder_name(name, "walk")


def test_the_latest_run_is_the_last_by_name(tmp_path: Path) -> None:
    space = AppSpace(tmp_path)
    assert space.latest_run() is None
    for run in ("20261207-1", "20261208-1"):
        (tmp_path / "runs" / run).mkdir(parents=True)
    latest = space.latest_run()
    assert latest is not None
    assert latest.root.name == "20261208-1"


def test_a_checkout_folder_never_climbs_out_of_sources() -> None:
    home = Workspace(Path("/home"))
    assert home.checkout("https://user:tok@github.com/o/r.git") == Path(
        "/home/sources/github.com_o_r")
    assert home.checkout("..").parent == Path("/home/sources")
