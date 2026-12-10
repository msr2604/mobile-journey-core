"""Platform profiles: what Android and iOS call things, picked by name."""

import pytest

from journey_core.errors import ConfigError, JourneyError
from journey_core.platform import (
    ANDROID,
    COMPOSE,
    IOS,
    PROFILES,
    SWIFTUI,
    UIKIT,
    VIEWS,
    PlatformProfile,
    Toolkit,
    UnknownPlatformError,
    profile_for,
    uiautomator,
)
from journey_core.screen import Element, frame_of, kind_of
from journey_core.testing import el

# ---- picking a profile -----------------------------------------------------------------

@pytest.mark.parametrize(("name", "profile"), [("android", ANDROID), ("Android", ANDROID),
                                               ("ANDROID", ANDROID), ("ios", IOS),
                                               ("iOS", IOS), ("IOS", IOS)])
def test_a_profile_is_found_by_its_name_in_any_case(name: str, profile: PlatformProfile) -> None:
    assert profile_for(name) is profile


def test_every_profile_is_listed_under_its_own_name() -> None:
    assert PROFILES == {"android": ANDROID, "ios": IOS}


def test_an_unknown_platform_names_the_known_ones() -> None:
    with pytest.raises(UnknownPlatformError, match=r"'windows'.*android, ios"):
        profile_for("windows")


def test_an_unknown_platform_is_a_setup_mistake_and_still_a_value_error() -> None:
    for caught in (UnknownPlatformError, ConfigError, JourneyError, ValueError):
        with pytest.raises(caught):
            profile_for("symbian")
    assert issubclass(UnknownPlatformError, ConfigError)
    assert issubclass(UnknownPlatformError, ValueError)


# ---- the two profiles ------------------------------------------------------------------

def test_the_profiles_say_their_names_and_labels() -> None:
    assert (ANDROID.name, ANDROID.label) == ("android", "Android")
    assert (IOS.name, IOS.label) == ("ios", "iOS")


def test_android_has_a_back_button_and_ios_does_not() -> None:
    assert "back" in IOS.back_action
    assert ANDROID.back_action


def test_touch_targets_follow_each_platforms_guidance() -> None:
    assert ANDROID.touch_target == 48
    assert IOS.touch_target == 44


def test_the_system_ui_and_permission_askers_are_named() -> None:
    assert "com.android.systemui" in ANDROID.system_ui
    assert "com.google.android.permissioncontroller" in ANDROID.permission_packages
    assert IOS.system_ui == IOS.permission_packages == {"com.apple.springboard"}


def test_only_android_knows_dialogs_drawers_and_underlined_fields_by_id() -> None:
    assert "alertTitle" in ANDROID.dialog_ids
    assert "design_bottom_sheet" in ANDROID.layer_ids
    assert ANDROID.drawer_kinds == ("DrawerLayout",)
    assert ANDROID.underlined_fields
    assert IOS.dialog_ids == ()
    assert IOS.layer_ids == frozenset()
    assert IOS.drawer_kinds == IOS.drawer_panel_kinds == IOS.drawer_id_words == ()
    assert not IOS.underlined_fields


def test_both_platforms_show_web_pages_in_a_web_view() -> None:
    assert ANDROID.content_kinds == IOS.content_kinds == ("WebView",)


def test_every_role_has_words_and_a_text_field_has_kinds() -> None:
    for profile in (ANDROID, IOS):
        roles = dict(profile.roles)
        assert {"checkbox", "switch", "slider", "tab", "button", "image"} <= set(roles)
        assert all(roles.values())
        assert "TextField" in profile.edit_kinds
        assert "" in profile.kind_tails
    assert "EditText" in ANDROID.edit_kinds


# ---- toolkits --------------------------------------------------------------------------

def test_each_platform_lists_its_two_toolkits() -> None:
    assert ANDROID.toolkits == (VIEWS, COMPOSE)
    assert IOS.toolkits == (UIKIT, SWIFTUI)
    assert [t.name for t in (VIEWS, COMPOSE, UIKIT, SWIFTUI)] == [
        "Android Views", "Jetpack Compose", "UIKit", "SwiftUI"]


def test_only_compose_wraps_an_item_in_a_box_of_the_same_size() -> None:
    assert COMPOSE.same_size_wrapper
    assert not any(t.same_size_wrapper for t in (VIEWS, UIKIT, SWIFTUI))
    assert ANDROID.wraps_same_size()
    assert not IOS.wraps_same_size()


def test_a_toolkit_wraps_nothing_unless_it_says_so() -> None:
    assert Toolkit("Flutter").same_size_wrapper is False


# ---- ids -------------------------------------------------------------------------------

def test_on_android_an_own_id_has_the_id_mark() -> None:
    assert ANDROID.is_own_id("org.wikipedia:id/search")
    assert ANDROID.is_own_id("android:id/button1")
    assert not ANDROID.is_own_id("cite_note-1")
    assert not ANDROID.is_own_id("")


def test_on_ios_any_identifier_is_the_apps_own() -> None:
    assert IOS.is_own_id("searchField")
    assert not IOS.is_own_id("")


def test_shared_ids_are_androids_own_dialog_buttons() -> None:
    assert ANDROID.is_shared_id("android:id/button1")
    assert not ANDROID.is_shared_id("org.wikipedia:id/search")
    assert not IOS.is_shared_id("android:id/button1")


def test_a_short_id_drops_whose_id_it_is() -> None:
    assert ANDROID.short_id("org.wikipedia:id/search") == "search"
    assert ANDROID.short_id("search") == "search"
    assert IOS.short_id("org.wikipedia:id/search") == "org.wikipedia:id/search"


def test_id_words_read_as_a_person_would() -> None:
    assert ANDROID.id_words("org.x:id/btnPublish") == "btn Publish"
    assert ANDROID.id_words("org.x:id/save_changes") == "save changes"
    assert IOS.id_words("closeButton") == "close Button"


# ---- kinds of control ------------------------------------------------------------------

def test_a_scroller_is_known_by_its_class_or_by_scrolling() -> None:
    assert ANDROID.is_scroller(el(0, "", cls="androidx.recyclerview.widget.RecyclerView"))
    assert ANDROID.is_scroller(el(0, "", cls="androidx.core.widget.NestedScrollView"))
    assert ANDROID.is_scroller(el(0, "", cls="android.view.View", scrollable=True))
    assert not ANDROID.is_scroller(el(0, "", cls="android.widget.Button"))
    assert IOS.is_scroller(el(0, "", cls="XCUIElementTypeTable"))
    assert not IOS.is_scroller(el(0, "", cls="android.widget.ListView"))


def test_a_map_is_known_by_what_it_calls_itself_on_android() -> None:
    assert ANDROID.is_map(el(0, "", desc="Google Map"))
    assert not ANDROID.is_map(el(0, "", desc=""))
    assert not ANDROID.is_map(el(0, "", desc="A map of the park"))
    assert not IOS.is_map(el(0, "", desc="Google Map"))


# ---- sizes -----------------------------------------------------------------------------

def test_a_reported_density_is_used_as_is() -> None:
    assert ANDROID.units_per_pixel((1080, 2400), known=0.38) == (0.38, False)


def test_without_a_density_the_shorter_side_is_taken_as_a_typical_phone() -> None:
    upp, guessed = ANDROID.units_per_pixel((1080, 2400))
    assert guessed
    assert upp == pytest.approx(412 / 1080)
    assert ANDROID.units_per_pixel((2400, 1080)) == (upp, True)
    upp, guessed = IOS.units_per_pixel((1170, 2532))
    assert guessed
    assert upp == pytest.approx(390 / 1170)


def test_a_screen_of_no_size_is_one_unit_per_pixel_and_a_guess() -> None:
    assert ANDROID.units_per_pixel((0, 0)) == (1.0, True)
    assert ANDROID.units_per_pixel((0, 0), known=0.0) == (1.0, True)


# ---- frames, through a profile ---------------------------------------------------------

def screen(*ids: str) -> list[Element]:
    return [el(i, f"c{i}", resource_id=rid) for i, rid in enumerate(ids)]


def test_a_profile_reads_frames_with_its_own_idea_of_an_own_id() -> None:
    page = screen("org.x:id/back", "org.x:id/share", "cite_note-1")
    scrolled = screen("org.x:id/back", "org.x:id/share", "cite_note-7")
    assert ANDROID.own_ids(page) == {"org.x:id/back", "org.x:id/share"}
    assert IOS.own_ids(page) == {"org.x:id/back", "org.x:id/share", "cite_note-1"}
    assert ANDROID.frame_of(page) == frame_of(page, ANDROID.is_own_id)
    assert ANDROID.same_frame(page, scrolled)
    assert not IOS.same_frame(page, scrolled)          # 2 of 4 ids in common


def test_a_profile_falls_back_to_the_kind_of_screen_without_own_ids() -> None:
    page = screen("cite_note-1")
    assert ANDROID.frame_of(page) == kind_of(page)


DUMP = """<?xml version='1.0' encoding='UTF-8'?>
<hierarchy rotation="0">
 <node index="0" text="" class="android.widget.FrameLayout" package="org.example.app"
       clickable="false" enabled="true" bounds="[0,0][1080,2400]">
  <node index="0" text="" class="android.widget.LinearLayout" package="org.example.app"
        clickable="true" enabled="true" focusable="true" bounds="[0,200][1080,400]">
   <node index="0" text="Saved places" class="android.widget.TextView"
         package="org.example.app" clickable="false" enabled="true" bounds="[40,240][600,360]"/>
  </node>
  <node index="1" text="" hint="Search" class="android.widget.EditText"
        package="org.example.app" clickable="true" enabled="true" bounds="[0,400][1080,560]"/>
 </node>
</hierarchy>"""


def test_a_plain_android_dump_is_read_into_a_screen() -> None:
    screen = uiautomator.screen_from_dump(DUMP, png=b"picture")
    assert (screen.foreground, screen.size, screen.png) == (
        "org.example.app", (1080, 2400), b"picture")
    row = next(e for e in screen.elements if e.clickable and not e.editable)
    assert row.label == "Saved places"                       # a row is named by its child's text
    field = next(e for e in screen.elements if e.editable)
    assert field.text == "Search"                            # an empty field shows its hint
    assert uiautomator.screen_from_dump("not xml").elements == ()
