import json

import pytest

from journey_core.heard import CAME_BACK, NO_NEW_STOP, Heard, Stop, heard_from_dict


def test_a_listen_goes_to_json_and_back() -> None:
    heard = Heard("TalkBack 17.0.0", "android",
                  (Stop("Search Wikipedia, Button", "Double-tap to activate"), Stop("Explore")),
                  CAME_BACK)
    back = heard_from_dict(json.loads(json.dumps(heard.to_dict())))
    assert back == heard
    assert back.whole
    assert back.stops[0].spoken() == "Search Wikipedia, Button. Double-tap to activate"
    assert back.stops[1].spoken() == "Explore"


def test_a_listen_that_stopped_early_is_not_the_whole_screen() -> None:
    assert not Heard("TalkBack", "android", (Stop("a"),), NO_NEW_STOP).whole


@pytest.mark.parametrize("raw", [
    [], {"stops": []}, {"stops": "x", "ended": CAME_BACK},
    {"stops": [{"hint": "h"}], "ended": CAME_BACK}, {"stops": [], "ended": "done"},
])
def test_anything_else_is_refused_plainly(raw: object) -> None:
    with pytest.raises(ValueError, match=r"listen|stop|ended"):
        heard_from_dict(raw)
