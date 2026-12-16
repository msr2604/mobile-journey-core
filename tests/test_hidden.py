"""What an app keeps from screen readers, found with a second, compressed dump."""

from journey_core.platform import ANDROID, IOS
from journey_core.platform.uiautomator import mark_hidden, parse
from journey_core.screen import Element, Observation, screen_from_dict, screen_to_dict


def node(text: str, top: int, clickable: bool = False) -> str:
    return (f'<node class="android.widget.TextView" text="{text}" '
            f'clickable="{str(clickable).lower()}" bounds="[0,{top}][100,{top + 50}]"/>')


def dump(*nodes: str) -> str:
    return "<hierarchy>" + "".join(nodes) + "</hierarchy>"


def test_what_the_compressed_dump_leaves_out_is_hidden() -> None:
    found = parse(dump(node("Trash", 0, True), node("Trash", 60), node("Save", 120, True)))
    assert mark_hidden(found, dump(node("Trash", 60), node("Save", 120, True))) == 1
    assert [e.hidden for e in found] == [True, False, False]


def test_two_equal_views_are_told_apart_by_how_many_there_are() -> None:
    found = parse(dump(node("Play", 0), node("Play", 0)))
    assert mark_hidden(found, dump(node("Play", 0))) == 1


def test_a_second_dump_of_another_screen_marks_nothing() -> None:
    for other in (dump(node("Elsewhere", 0)), "", "not xml"):
        found = parse(dump(node("Trash", 0), node("Save", 60)))
        assert mark_hidden(found, other) == 0
        assert not any(e.hidden for e in found)


def test_a_layout_with_no_words_is_not_called_hidden() -> None:
    frame = '<node class="android.widget.FrameLayout" bounds="[0,0][100,100]"/>'
    found = parse(dump(frame, node("Save", 0)))
    assert mark_hidden(found, dump(node("Save", 0))) == 0


def test_hidden_is_saved_and_an_older_save_reads_as_not_hidden() -> None:
    screen = Observation(b"", (Element(0, "View", hidden=True),), "app", (10, 10))
    saved = screen_to_dict(screen)
    assert screen_from_dict(saved).elements[0].hidden
    del saved["elements"][0]["hidden"]  # type: ignore[index]
    assert not screen_from_dict(saved).elements[0].hidden


def test_a_platform_says_what_its_screens_cannot_tell() -> None:
    assert ANDROID.tells_focus
    assert not IOS.tells_focus
    assert ANDROID.reads_in_list_order
    assert not IOS.reads_in_list_order
    words = Element(0, "StaticText", desc="Moon")
    assert (IOS.drawn_text(words), ANDROID.drawn_text(words)) == ("Moon", "")
    assert IOS.drawn_text(Element(0, "Button", desc="Back")) == ""
