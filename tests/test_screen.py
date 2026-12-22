"""Screens as plain data: elements, one look at the phone, and the fingerprints of a screen."""

import json
from dataclasses import replace
from typing import Any

import pytest

from journey_core.screen import (
    MAX_TEXT_CHARS,
    MAX_TEXTS,
    MIN_IDS,
    Element,
    Observation,
    frame_of,
    kind_of,
    own_ids,
    same_frame,
    screen_from_dict,
    screen_to_dict,
    signature,
    structure,
    texts_of,
)
from journey_core.testing import PNG, el


def android_own(resource_id: str) -> bool:
    return ":id/" in resource_id


def ided(index: int, label: str, rid: str, **more: Any) -> Element:
    return el(index, label, resource_id=rid, **more)


# ---- Element ---------------------------------------------------------------------------

def test_an_elements_label_prefers_its_description_to_its_text() -> None:
    assert el(0, "Save", desc="Save changes").label == "Save changes"
    assert el(0, "  Save  ").label == "Save"


def test_an_element_without_words_of_its_own_is_named_by_its_childrens_texts_once_each() -> None:
    e = el(0, "", child_text=["Inbox", "", "3 new", "Inbox"])
    assert e.label == "Inbox 3 new"
    assert el(0, "").label == ""


def test_an_elements_kind_is_the_last_word_of_its_class() -> None:
    assert el(0, "x", cls="android.widget.Button").kind == "Button"
    assert el(0, "x", cls="XCUIElementTypeButton").kind == "XCUIElementTypeButton"


def test_a_short_id_drops_everything_up_to_the_last_slash() -> None:
    assert el(0, "x", resource_id="org.wikipedia:id/search").short_id == "search"
    assert el(0, "x", resource_id="searchField").short_id == "searchField"
    assert el(0, "x").short_id == ""


def test_center_and_area_come_from_the_bounds() -> None:
    e = el(0, "x", bounds=(100, 200, 301, 401))
    assert e.center == (200, 300)
    assert e.area == 201 * 201


def test_an_element_with_inverted_bounds_has_no_area() -> None:
    assert el(0, "x", bounds=(300, 300, 100, 500)).area == 0
    assert el(0, "x", bounds=(0, 0, 0, 0)).area == 0


def test_an_element_is_actionable_only_when_enabled_visible_and_it_does_something() -> None:
    assert el(0, "Tap me").actionable
    assert not el(0, "Off", enabled=False).actionable
    assert not el(0, "Hidden", bounds=(0, 0, 0, 0)).actionable
    assert not el(0, "Just text", clickable=False).actionable
    for how in ("long_clickable", "scrollable", "editable"):
        flags: dict[str, Any] = {how: True}
        assert el(0, "x", clickable=False, **flags).actionable


def test_contains_counts_the_edges_of_the_element() -> None:
    e = el(0, "x", bounds=(10, 20, 30, 40))
    assert e.contains(10, 20)
    assert e.contains(30, 40)
    assert e.contains(20, 30)
    assert not e.contains(9, 30)
    assert not e.contains(20, 41)


# ---- saving and loading a look -----------------------------------------------------------

def a_look() -> Observation:
    return Observation(
        png=PNG,
        elements=(ided(0, "Search", "org.x:id/search", child_text=["a", "b"], checked=True),
                  el(1, "Name", cls="android.widget.EditText", editable=True, focused=True)),
        foreground="org.x", size=(1080, 2400), keyboard=True, keyboard_top=1500,
        units_per_pixel=0.38,
        overlays=(el(9, "New message", package="com.android.systemui"),))


def test_a_look_survives_being_saved_as_json_and_read_back_except_for_its_picture() -> None:
    obs = a_look()
    raw = json.loads(json.dumps(screen_to_dict(obs)))
    back = screen_from_dict(raw)
    assert back.png == b""
    assert back == replace(obs, png=b"")
    assert isinstance(back.elements[0].bounds, tuple)


def test_a_look_read_back_carries_the_picture_it_is_given() -> None:
    assert screen_from_dict(screen_to_dict(a_look()), png=PNG).png == PNG


def test_a_saved_look_has_no_picture_in_it() -> None:
    assert "png" not in screen_to_dict(a_look())


def test_a_look_saved_before_density_was_kept_loads_with_no_density() -> None:
    raw = screen_to_dict(a_look())
    del raw["units_per_pixel"]
    assert screen_from_dict(raw).units_per_pixel is None


@pytest.mark.parametrize("value", [0, -1.5, True, "0.4", None])
def test_a_density_that_is_not_a_positive_number_loads_as_unknown(value: object) -> None:
    raw = screen_to_dict(a_look())
    raw["units_per_pixel"] = value
    assert screen_from_dict(raw).units_per_pixel is None


def test_an_integer_density_loads_as_a_float() -> None:
    loaded = screen_from_dict({"units_per_pixel": 2})
    assert loaded.units_per_pixel == 2.0
    assert isinstance(loaded.units_per_pixel, float)


def test_an_empty_saved_look_loads_with_safe_defaults() -> None:
    obs = screen_from_dict({})
    assert obs == Observation(png=b"", elements=(), foreground="", size=(0, 0))
    assert screen_from_dict({"keyboard_top": None}).keyboard_top == 0


def test_fields_a_newer_version_saved_are_ignored_and_missing_bounds_are_zero() -> None:
    obs = screen_from_dict({"elements": [{"index": 3, "cls": "Button", "from_the_future": 1}]})
    assert obs.elements == (Element(index=3, cls="Button"),)
    assert obs.elements[0].bounds == (0, 0, 0, 0)


# ---- what kind of screen ---------------------------------------------------------------

def article(words: str) -> list[Element]:
    return [ided(0, "Back", "org.x:id/back"), ided(1, "Share", "org.x:id/share"),
            el(2, words, cls="android.widget.TextView", clickable=False,
               resource_id="org.x:id/body")]


def test_two_screens_of_one_kind_share_a_kind_whatever_their_words() -> None:
    assert kind_of(article("An article on cats")) == kind_of(article("Un article sur les chats"))


def test_a_screen_with_other_controls_is_another_kind() -> None:
    settings = [*article("x"), ided(3, "Dark theme", "org.x:id/theme")]
    assert kind_of(settings) != kind_of(article("x"))


def test_signature_notices_changed_words_where_kind_of_does_not() -> None:
    a, b = article("Cats"), article("Dogs")
    assert kind_of(a) == kind_of(b)
    assert signature(a) != signature(b)


def test_signature_notices_a_box_being_checked() -> None:
    off = [el(0, "Wi-Fi", cls="android.widget.Switch")]
    on = [el(0, "Wi-Fi", cls="android.widget.Switch", checked=True)]
    assert signature(off) != signature(on)
    assert signature(off) == signature(list(off))


def test_fingerprints_ignore_elements_that_are_not_on_screen() -> None:
    hidden = el(5, "Gone", bounds=(0, 0, 0, 0), resource_id="org.x:id/gone")
    screen = article("x")
    assert kind_of([*screen, hidden]) == kind_of(screen)
    assert signature([*screen, hidden]) == signature(screen)


def test_fingerprints_are_short_and_do_not_depend_on_element_order() -> None:
    screen = article("x")
    assert len(kind_of(screen)) == 12
    assert len(signature(screen)) == 12
    assert kind_of(screen) == kind_of(tuple(reversed(screen)))
    assert signature(screen) == signature(tuple(reversed(screen)))


def test_with_enough_ids_where_a_control_sits_does_not_change_the_kind() -> None:
    moved = [ided(0, "Back", "org.x:id/back", bounds=(0, 2000, 100, 2100)),
             ided(1, "Share", "org.x:id/share"),
             el(2, "x", cls="android.widget.TextView", clickable=False,
                resource_id="org.x:id/body")]
    assert kind_of(moved) == kind_of(article("x"))


def test_without_ids_where_a_control_sits_tells_screens_apart() -> None:
    top = [el(0, "Go", bounds=(0, 0, 100, 100)), el(1, "x", bounds=(0, 0, 1000, 2000),
                                                       clickable=False)]
    bottom = [el(0, "Go", bounds=(0, 1900, 100, 2000)), el(1, "x", bounds=(0, 0, 1000, 2000),
                                                            clickable=False)]
    assert kind_of(top) != kind_of(bottom)


def test_without_ids_the_kind_still_ignores_which_words_are_shown() -> None:
    def screen(word: str) -> list[Element]:
        return [el(0, word), el(1, word + " more", clickable=False)]

    assert kind_of(screen("Hello")) == kind_of(screen("Bonjour"))


def test_without_ids_roughly_how_much_text_there_is_tells_screens_apart() -> None:
    def with_texts(n: int) -> list[Element]:
        return [el(0, "Go")] + [el(i, f"t{i}", clickable=False, bounds=(0, 0, 10, 10))
                                for i in range(1, n + 1)]

    assert kind_of(with_texts(2)) == kind_of(with_texts(3))
    assert kind_of(with_texts(3)) != kind_of(with_texts(4))
    assert kind_of(with_texts(10)) != kind_of(with_texts(11))
    assert kind_of(with_texts(0)) != kind_of(with_texts(1))


def test_one_id_is_not_enough_and_positions_count() -> None:
    assert MIN_IDS == 2
    def one_id(y: int) -> list[Element]:
        return [ided(0, "Go", "org.x:id/go", bounds=(0, y, 100, y + 100)),
                el(1, "frame", clickable=False, bounds=(0, 0, 1000, 2000))]

    assert kind_of(one_id(0)) != kind_of(one_id(1800))


def test_an_empty_screen_has_a_kind() -> None:
    assert kind_of([]) == kind_of(())
    assert len(kind_of([])) == 12


def test_structure_is_another_name_for_kind_of() -> None:
    for screen in (article("x"), [el(0, "Go")], []):
        assert structure(screen) == kind_of(screen)


# ---- frames ----------------------------------------------------------------------------

def test_own_ids_leave_out_a_web_pages_ids_and_hidden_controls() -> None:
    elements = [*article("x"), ided(3, "Footnote", "cite_note-1"),
                ided(4, "Gone", "org.x:id/gone", bounds=(0, 0, 0, 0))]
    assert own_ids(elements, android_own) == {"org.x:id/back", "org.x:id/share",
                                              "org.x:id/body"}


def test_a_scrolled_article_is_the_same_frame() -> None:
    top = [*article("x"), ided(3, "Intro", "cite_note-1")]
    scrolled = [*article("y"), ided(3, "History", "cite_note-9")]
    assert frame_of(top, android_own) == frame_of(scrolled, android_own)
    assert same_frame(top, scrolled, android_own)


def test_a_screen_without_enough_own_ids_falls_back_to_its_kind() -> None:
    screen = [el(0, "Go"), ided(1, "Note", "cite_note-1")]
    assert frame_of(screen, android_own) == kind_of(screen)


def test_nearly_all_the_same_own_ids_is_still_the_same_screen() -> None:
    ids = [f"org.x:id/c{i}" for i in range(10)]
    full = [ided(i, "x", rid) for i, rid in enumerate(ids)]
    one_less = full[:-1]                          # 9 of 10 in common: 0.9
    two_less = full[:-2]                          # 8 of 10: 0.8, under the line
    assert same_frame(full, one_less, android_own)
    assert not same_frame(full, two_less, android_own)


def test_two_screens_with_no_own_ids_and_different_kinds_are_not_the_same() -> None:
    a = [el(0, "Go", bounds=(0, 0, 100, 100))]
    b = [el(0, "Go", bounds=(0, 1900, 100, 2000)), el(1, "big", bounds=(0, 0, 1000, 2000))]
    assert not same_frame(a, b, android_own)


# ---- texts -----------------------------------------------------------------------------

def test_texts_are_distinct_in_order_and_include_what_is_read_out() -> None:
    elements = [el(0, "Search", desc="Search Wikipedia"), el(1, "Search"),
                el(2, "  two   words  ")]
    assert texts_of(elements) == ["Search", "Search Wikipedia", "two words"]


def test_shown_texts_only_leave_out_descriptions() -> None:
    elements = [el(0, "Save", desc="Save it"), el(1, "Cancel"), el(2, "", desc="Menu")]
    assert texts_of(elements, spoken=False) == ["Save", "Cancel"]


def test_a_screen_that_shows_its_words_as_descriptions_keeps_them() -> None:
    flutter = [el(0, "", desc="Home"), el(1, "Title", desc="Settings")]
    assert texts_of(flutter, spoken=False) == ["Home", "Title", "Settings"]


def test_a_search_box_does_not_hide_the_words_around_it() -> None:
    """iOS gives only what is typed in a field (or its hint) as text. One search box listed
    three times made a whole page look like it had text enough, and its words were lost."""
    page = [el(i, "Search episodes", cls="SearchField", editable=True) for i in range(3)]
    page += [el(3, "", desc="Episode 257", cls="StaticText"), el(4, "", desc="Follow")]
    assert texts_of(page, spoken=False) == ["Search episodes", "Episode 257", "Follow"]


def test_a_pictures_name_is_not_a_word_on_the_screen() -> None:
    """iOS gives every word as a label, and names a plain picture after its file. That name
    is not drawn, and VoiceOver passes the picture by. A picture that can be pressed is a
    stop, and a picture with a caption in its name (Flutter merges the two) shows it."""
    ios = [el(0, "", desc="Profile", cls="StaticText", clickable=False),
           el(1, "", desc="profile-retry", cls="Image", clickable=False),
           el(2, "", desc="ladybug.fill", cls="Image", clickable=False),
           el(3, "", desc="discover_add", cls="Image", clickable=True),
           el(4, "", desc="Red shoes, 20 dollars", cls="android.widget.ImageView",
              clickable=False)]
    assert texts_of(ios, spoken=False) == ["Profile", "discover_add", "Red shoes, 20 dollars"]
    assert "profile-retry" in texts_of(ios)          # asked for everything read out


def test_long_texts_are_cut_and_many_texts_are_capped() -> None:
    assert texts_of([el(0, "a" * 500)]) == ["a" * MAX_TEXT_CHARS]
    many = [el(i, f"t{i}") for i in range(MAX_TEXTS + 20)]
    assert len(texts_of(many)) == MAX_TEXTS
