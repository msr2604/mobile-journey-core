"""What a real screen reader said on one screen, stop by stop.

A listen moves the screen reader's focus forward, one swipe at a time, from where it starts
to where it comes back round (or stops finding anything new). Each stop is what was spoken
when the focus landed there: the text, and the usage hint spoken after it ("Double-tap to
activate"), kept apart so the two can be told apart.

    {"reader": "TalkBack 17.0.0", "platform": "android",
     "ended": "came back to the start",
     "stops": [{"text": "Search Wikipedia, Button", "hint": "Double-tap to activate"}, ...]}

`ended` says why the listen stopped, so a short list is never taken for a whole screen:

- "came back to the start": the focus went round the screen once; every stop is here
- "no new stop": two swipes in a row moved nowhere new (the end of the screen, or stuck)
- "stop limit": the listen gave up after its most stops; the screen may have more
- "nothing heard": the reader said nothing at all (not on, or its log is off)

Takes in:   speech, stop by stop, or the JSON above
Gives back: `Heard` and its JSON
Depends on: nothing
"""

from dataclasses import dataclass
from typing import Any

CAME_BACK = "came back to the start"
NO_NEW_STOP = "no new stop"
STOP_LIMIT = "stop limit"
NOTHING_HEARD = "nothing heard"
ENDINGS = (CAME_BACK, NO_NEW_STOP, STOP_LIMIT, NOTHING_HEARD)


@dataclass(frozen=True)
class Stop:
    """One place the focus landed: what was said there, and the hint said after it."""

    text: str
    hint: str = ""

    def spoken(self) -> str:
        """All of it, in the order it is spoken."""
        return f"{self.text}. {self.hint}" if self.hint else self.text


@dataclass(frozen=True)
class Heard:
    """One screen, as a real screen reader read it out."""

    reader: str                      # the screen reader and its version: "TalkBack 17.0.0"
    platform: str                    # "android" or "ios"
    stops: tuple[Stop, ...]
    ended: str                       # one of ENDINGS

    @property
    def whole(self) -> bool:
        """True when the focus went round the whole screen, so no stop is missing."""
        return self.ended == CAME_BACK

    def to_dict(self) -> dict[str, Any]:
        return {"reader": self.reader, "platform": self.platform, "ended": self.ended,
                "stops": [{"text": s.text, "hint": s.hint} if s.hint else {"text": s.text}
                          for s in self.stops]}


def heard_from_dict(raw: Any) -> Heard:
    """A `Heard` from its JSON. Raises ValueError on anything that is not one."""
    if not isinstance(raw, dict):
        raise ValueError("a listen is a JSON object")
    stops = raw.get("stops")
    if not isinstance(stops, list):
        raise ValueError("a listen needs a list of stops")
    ended = raw.get("ended")
    if ended not in ENDINGS:
        raise ValueError(f"'ended' must be one of {', '.join(ENDINGS)}, not {ended!r}")
    read: list[Stop] = []
    for stop in stops:
        if not isinstance(stop, dict) or not isinstance(stop.get("text"), str):
            raise ValueError("each stop needs its text")
        hint = stop.get("hint", "")
        read.append(Stop(stop["text"], hint if isinstance(hint, str) else ""))
    return Heard(reader=str(raw.get("reader", "")), platform=str(raw.get("platform", "")),
                 stops=tuple(read), ended=ended)
