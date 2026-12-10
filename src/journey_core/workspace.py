"""Where everything the journey tools write lives. One place knows the folder layout.

This is the shared layout of the whole family (finder, walker, accessibility lens and
mobile-journeys itself), so each tool can read what another wrote. Some files are written
by one tool only; they are named here so no two tools pick the same name, and core never
reads or writes them itself.

    <home>/apps/<app>/<platform>/book.json        the journey list (live views read this)
    <home>/apps/<app>/<platform>/events.jsonl     every change to it, in order
    <home>/apps/<app>/<platform>/research/        raw research replies, for audit
    <home>/apps/<app>/<platform>/source.json      screens and paths counted from source
    <home>/apps/<app>/<platform>/answer_key.json  the truth, written by a person (score)
    <home>/apps/<app>/<platform>/results.json     what the checks said (mobile-journeys)
    <home>/apps/<app>/<platform>/walks/<walk>/    walks made for modules: by ear, dark...
    <home>/apps/<app>/<platform>/runs/<run>/      one exploration: steps, shots, coverage
    <home>/apps/<app>/<platform>/walks/<walk>/runs/<run>/walk.json   how each journey ended
    <home>/sources/<owner>_<repo>/                source checkouts
    <home>/lessons.json                           suggested changes to journey itself
    <home>/apps.toml                              your own apps (journey_core.catalog)
    <home>/telemetry/events.jsonl                 what journey recorded of its own use
    <home>/telemetry/install                      a random id for this workspace (telemetry)
"""

import re
from dataclasses import dataclass
from pathlib import Path

from journey_core.catalog import App, Platform
from journey_core.errors import ConfigError

CAPTURE_WALK = "capture"
WALKS, RUNS, SHOTS, THUMBS = "walks", "runs", "shots", "thumbs"

# A screenshot's path under the apps folder, as the dashboard asks for it: app, platform,
# walk ("" for the app's own runs), run, number, the other way it was kept ("dark"), type.
# A walk or run folder may hold a dot (`folder_name` keeps them) but never starts with one,
# so ".." cannot be asked for.
FOLDER = r"[\w-][\w.-]*"
SHOT_PATH = (rf"([\w-]+)/({'|'.join(p.value for p in Platform)})/(?:{WALKS}/({FOLDER})/)?"
             rf"{RUNS}/({FOLDER})/{SHOTS}/(\d{{1,6}})(?:\.([a-z][\w-]{{0,40}}))?\.(png|jpg)\Z")


def folder_name(name: str, what: str) -> str:
    """`name` as one folder inside its parent: anything but letters, digits, "." and "-"
    becomes "-", and it never starts with a dot (a hidden folder, which the dashboard does
    not serve). Raises ConfigError when nothing is left but dots ("..", "."), which would
    point at the parent folder or above it, where the real journey list lives."""
    folder = re.sub(r"[^\w.-]+", "-", name).strip("-").lstrip(".-")
    if folder.strip(".-") == "":
        raise ConfigError(f"{name!r} cannot name a {what} folder: use letters or digits")
    return folder


@dataclass(frozen=True, slots=True)
class AppSpace:
    """The folder of one app on one platform."""

    root: Path

    @property
    def book(self) -> Path:
        return self.root / "book.json"

    @property
    def events(self) -> Path:
        return self.root / "events.jsonl"

    @property
    def research(self) -> Path:
        return self.root / "research"

    @property
    def source(self) -> Path:
        return self.root / "source.json"

    @property
    def answer_key(self) -> Path:
        return self.root / "answer_key.json"

    @property
    def results(self) -> Path:
        """What the checks said about this app's journeys (written by mobile-journeys)."""
        return self.root / "results.json"

    @property
    def activity(self) -> Path:
        """What the command working on this app is doing right now (written by mobile-journeys)."""
        return self.root / "activity.json"

    def walk(self, kind: str) -> "AppSpace":
        """A scratch space for walks made for modules (by ear, large text, another
        language...): its own copy of the journey list and its own runs, so the real ones
        are not touched. "language=fr" lives in the folder "language-fr"."""
        return AppSpace(self.walks / folder_name(kind, "walk"))

    @property
    def walks(self) -> Path:
        """The folder that holds every walk made for modules."""
        return self.root / WALKS

    def walk_books(self) -> list[Path]:
        """The journey list of each walk made for modules, by the walk's folder name."""
        return sorted(self.walks.glob("*/book.json")) if self.walks.is_dir() else []

    @property
    def captures(self) -> "AppSpace":
        """Where the second pass lives: the saved route followed again, keeping each
        screen in dark mode, with larger text, in another language."""
        return self.walk(CAPTURE_WALK)

    @property
    def runs(self) -> Path:
        return self.root / RUNS

    def run(self, run_id: str) -> "RunSpace":
        return RunSpace(self.runs / folder_name(run_id, "run"))

    def latest_run(self) -> "RunSpace | None":
        if not self.runs.is_dir():
            return None
        runs = sorted(p for p in self.runs.iterdir() if p.is_dir())
        return RunSpace(runs[-1]) if runs else None


@dataclass(frozen=True, slots=True)
class RunSpace:
    """The folder of one exploration run."""

    root: Path

    @property
    def meta(self) -> Path:
        return self.root / "run.json"

    @property
    def steps(self) -> Path:
        return self.root / "steps.jsonl"

    @property
    def shots(self) -> Path:
        return self.root / SHOTS

    @property
    def thumbs(self) -> Path:
        """Small copies of the screenshots, for the dashboard's strips."""
        return self.root / THUMBS

    @property
    def walk_ended(self) -> Path:
        """In a walk made for checks: how each of its journeys ended (written by
        mobile-journeys)."""
        return self.root / "walk.json"

    @property
    def coverage(self) -> Path:
        return self.root / "coverage.json"

    @property
    def report(self) -> Path:
        return self.root / "report.html"


@dataclass(frozen=True, slots=True)
class Workspace:
    home: Path

    def app(self, app: App, platform: Platform) -> AppSpace:
        return AppSpace(self.home / "apps" / app.id / platform.value)

    @property
    def lessons(self) -> Path:
        return self.home / "lessons.json"

    @property
    def telemetry(self) -> Path:
        """What mobile-journeys recorded of its own use, one event a line (written by it)."""
        return self.home / "telemetry" / "events.jsonl"

    @property
    def install(self) -> Path:
        """A random id for this workspace, so its events can be told apart from another's
        without saying whose they are."""
        return self.home / "telemetry" / "install"

    @property
    def catalog(self) -> Path:
        """Your own apps, in the format of the built-in catalog."""
        return self.home / "apps.toml"

    def checkout(self, repo: str) -> Path:
        """Where `repo` is cloned: a folder named after its address, without the scheme,
        any user name or token, or a query ("owner/name" -> "owner_name"). The names are
        kept as they were, so a repository cloned before stays where it is."""
        address = re.sub(r"^[a-z+]+://", "", repo.strip(), flags=re.IGNORECASE)
        address = re.sub(r"^[^/@]+@", "", address)
        address = re.split(r"[?#]", address, maxsplit=1)[0].rstrip("/").removesuffix(".git")
        name = re.sub(r"[^\w.-]+", "_", address).strip("_")
        if name.strip(".") == "":     # "..", "." or nothing would name sources/ or above it
            name = f"_{name}"
        return self.home / "sources" / name
