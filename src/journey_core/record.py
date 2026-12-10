"""What a run leaves behind: screenshots, a step log, and a small record of the run itself."""

import json
import math
import re
import statistics
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

from journey_core.files import write_json
from journey_core.imaging import shrink_to_jpeg
from journey_core.screen import Observation, screen_from_dict, screen_to_dict
from journey_core.workspace import RunSpace

THUMB_SIDE = 520                     # longest side of a strip thumbnail, in pixels


@dataclass(slots=True)
class Step:
    seq: int
    at: str
    journey_id: str
    screen: str                      # the model's name for the screen
    showing: tuple[str, ...]         # code screens in front (referee; never shown to the model)
    thinking: str
    action: str
    outcome: str
    done: bool
    shot: str                        # screenshot file, relative to the run folder
    signature: str
    thumb: str = ""                  # the screenshot's small copy, when one was made
    prev_worked: str = ""            # the agent's verdict on its previous action
    prev_note: str = ""              # ...and what it saw
    fresh_start: bool = False        # the app had just been opened from the walk's snapshot:
                                     # nothing an earlier journey changed is left
    seconds: float = 0.0             # the model call
    look_s: float = 0.0              # reading the screen (elements + screenshot + referee)
    act_s: float = 0.0               # re-checking the screen and performing the action
    total_s: float = 0.0             # the whole turn
    relooks: int = 0                 # times the screen was still changing and was read again
    settled: bool = True             # False: it was still changing when the wait ran out
    reads: tuple[float, ...] = ()    # seconds each full read of the screen (elements +
                                     # screenshot) took since the step before; part of look_s
    probe: str = ""                  # what the walk's probes found on this screen (a file)
    tokens_in: int = 0
    tokens_out: int = 0
    tree: str = ""                   # the screen's elements as the screen reader gets them
    kind: str = ""                   # what was done: tap, long_press, type, scroll, back...
    target: int = -1                 # the element acted on (its index in `tree`), if any
    text: str = ""                   # what was typed
    submit: bool = False             # Enter was pressed after typing
    direction: str = ""              # which way a scroll went
    replayed: bool = False           # the move came from an earlier walk's recipe, not
                                     # from the model (the walker's replay)
    cost_usd: float = 0.0            # model calls of this step (and the second look it ended
                                     # with), at API list prices
    # the same screen under each variant the walk captures (dark, large-text...): for each
    # its screenshot and its elements, as files
    variants: dict[str, dict[str, Any]] = field(default_factory=dict)
    reopened: bool = False           # the app had just been (re)opened before this step, from
                                     # the snapshot or not: nothing on screen led here
    screen_kind: str = ""            # the screen's frame (journey_core.screen.frame_of): steps
                                     # on the same screen share it, and its variants


# The version of a run folder's layout: run.json and the lines of steps.jsonl. run.json
# carries it ("schema": 1); a run without one was written before it was kept, in layout 1.
RUN_SCHEMA = 1


@dataclass(slots=True)
class RunRecord:
    run_id: str
    app: str
    platform: str
    model: str
    effort: str
    prompt_version: str
    device: str
    app_version: str = ""
    snapshot: str = ""
    started_at: str = ""
    finished_at: str = ""
    stopped: str = ""
    moves: int = 0
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "RunRecord":
        """A saved run.json: its layout's version and any field a newer version added are
        left out."""
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in raw.items() if k in known})


class Recorder:
    def __init__(self, space: RunSpace) -> None:
        self._space = space
        space.shots.mkdir(parents=True, exist_ok=True)

    def save_shot(self, seq: int, png: bytes) -> tuple[str, str]:
        """Save the full-size screenshot and, when it can be made, a small copy for the
        dashboard's strips. Returns (file, thumbnail or ""), relative to the run folder."""
        full = self._space.shots / f"{seq:04d}.png"
        full.write_bytes(png)
        small = shrink_to_jpeg(png, THUMB_SIDE)
        if small is None:
            return self._relative(full), ""
        thumb = self._space.thumbs / f"{seq:04d}.jpg"
        thumb.parent.mkdir(exist_ok=True)
        thumb.write_bytes(small)
        return self._relative(full), self._relative(thumb)

    def _relative(self, path: Path) -> str:
        """A path inside the run folder, as the step log names it ("shots/0001.png")."""
        return path.relative_to(self._space.root).as_posix()

    def save_tree(self, seq: int, obs: Observation) -> str:
        """Save what a screen reader gets from this screen (its elements, as data), next to
        the screenshot. Checks that come after the walk (the accessibility checks: screen
        reader, colours) read it. Returns the file, relative to the run folder."""
        name = f"shots/{seq:04d}.json"
        write_json(self._space.root / name, screen_to_dict(obs))
        return name

    def save_variant(self, seq: int, name: str, obs: Observation,
                     same: bool = True, frame: str = "") -> dict[str, Any]:
        """Save the same screen as a variant shows it ("dark", "language=fr"): its
        screenshot and its elements, next to the step's own. `same`: it does show the
        step's screen (a menu that closed when the phone was switched does not: such a
        picture is kept for a person to look at, and never judged). `frame`: the frame of
        the screen it is a picture of (journey_core.screen.frame_of). Returns the two files,
        `same` and `frame`."""
        slug = variant_slug(name)
        shot, tree = f"shots/{seq:04d}.{slug}.png", f"shots/{seq:04d}.{slug}.json"
        (self._space.root / shot).write_bytes(obs.png)
        write_json(self._space.root / tree, screen_to_dict(obs))
        return {"shot": shot, "tree": tree, "same": same, "frame": frame}

    def save_probe(self, seq: int, found: dict[str, Any]) -> str:
        """Save what the walk's probes found on this screen. Returns the file."""
        name = f"shots/{seq:04d}.probe.json"
        write_json(self._space.root / name, found)
        return name

    def read_shot(self, file: str) -> bytes:
        path = _inside(self._space.root, file)
        if path is None:
            raise FileNotFoundError(f"{file!r} is not in the run folder")
        return path.read_bytes()

    def log_step(self, step: Step) -> None:
        with self._space.steps.open("a", encoding="utf-8") as f:
            f.write(json.dumps(asdict(step), ensure_ascii=False) + "\n")

    def save_run(self, record: RunRecord) -> None:
        write_json(self._space.meta, {"schema": RUN_SCHEMA, **asdict(record)})


def variant_slug(name: str) -> str:
    """A variant's name as its files are named, in the form the dashboard serves
    (journey_core.workspace.SHOT_PATH): lower case, starting with a letter, only letters,
    digits, "_" and "-" ("font=1.3x" -> "font-1-3x")."""
    slug = re.sub(r"[^a-z0-9_-]+", "-", name.lower()).strip("-")
    if not slug[:1].isalpha():
        slug = f"v-{slug}".rstrip("-")
    return slug[:41].rstrip("-")


def _inside(root: Path, file: str) -> Path | None:
    """`file` in the run folder, or None for a path that leads out of it (`../`, an absolute
    path, a link): a file named in a step log is never read from elsewhere."""
    if not file:
        return None
    path = (root / file).resolve()
    return path if path.is_relative_to(root.resolve()) else None


def screen_reads(seconds: Iterable[float]) -> dict[str, Any] | None:
    """How long the phone took to read its screen (elements + screenshot), over a run's
    reads: the median, the slowest 1 in 10 (90th percentile) and how many there were. None
    when none were timed: runs saved before reads were timed have no such figure."""
    times = sorted(float(t) for t in seconds)
    if not times:
        return None
    return {"median_s": round(statistics.median(times), 2),
            "p90_s": times[math.ceil(0.9 * len(times)) - 1], "reads": len(times)}


def step_reads(steps: Sequence[Mapping[str, Any]]) -> list[float]:
    """Every timed read of the screen in a step log (none in runs from before they were)."""
    return [float(t) for s in steps for t in s.get("reads") or ()]


def read_tree(space: RunSpace, file: str) -> Observation | None:
    """A screen saved by `save_tree` (without its picture), or None when there is none."""
    path = _inside(space.root, file)
    if path is None or not path.exists():
        return None
    try:
        return screen_from_dict(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None                              # a damaged file is a screen that was not saved


def read_probe(space: RunSpace, file: str) -> dict[str, Any]:
    """What the probes found on a step's screen ({} when they did not run there)."""
    path = _inside(space.root, file)
    if path is None or not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):                # damaged or unreadable: as if it did not run
        return {}
    return data if isinstance(data, dict) else {}


def read_steps(space: RunSpace) -> list[dict[str, Any]]:
    """The run's steps, in order. A line that is not a whole step (the one being written
    right now, cut off even mid-character) is skipped, never the whole log."""
    if not space.steps.exists():
        return []
    steps = []
    for raw in space.steps.read_bytes().splitlines():
        try:
            step = json.loads(raw.decode("utf-8"))
        except ValueError:               # UnicodeDecodeError and JSONDecodeError both
            continue
        if isinstance(step, dict):
            steps.append(step)
    return steps
