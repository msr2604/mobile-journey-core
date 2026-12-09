"""The app catalog: reading [[app]] TOML, checking every field, and looking apps up."""

from pathlib import Path

import pytest

from journey_core.catalog import (
    App,
    Framework,
    Platform,
    ScopeRule,
    find_in,
    parse_catalog,
    read_catalog,
)
from journey_core.errors import ConfigError

WIKIPEDIA = """
[[app]]
id = "wikipedia"
name = "Wikipedia"
kind = "reference"
framework = "native-views"
account = "none"
android_package = "org.wikipedia"
ios_bundle = "org.wikimedia.wikipedia"
android_repo = "wikimedia/apps-android-wikipedia"
ios_repo = "https://github.com/wikimedia/wikipedia-ios.git"
source_subdir = "app/src"
sites = ["wikipedia.org", "wikimedia.org"]
snapshot = "wiki-clean"

[[app.scope_rule]]
pattern = "LoginActivity"
scope = "sign_in"
why = "the login screen"
"""


def one(text: str, *, own: bool = False) -> App:
    (app,) = parse_catalog(text, own=own, where="test.toml")
    return app


def bad(text: str, match: str) -> None:
    with pytest.raises(ConfigError, match=match):
        parse_catalog(text, own=False, where="test.toml")


def minimal(**fields: str) -> str:
    lines = {"id": '"demo"', "name": '"Demo"', "android_package": '"com.example.demo"', **fields}
    return "[[app]]\n" + "".join(f"{k} = {v}\n" for k, v in lines.items() if v)


# ---- reading ---------------------------------------------------------------------------

def test_every_field_of_an_app_is_read() -> None:
    app = one(WIKIPEDIA)
    assert app == App(
        id="wikipedia", name="Wikipedia", kind="reference", framework=Framework.NATIVE_VIEWS,
        account="none", android_package="org.wikipedia", ios_bundle="org.wikimedia.wikipedia",
        android_repo="wikimedia/apps-android-wikipedia",
        ios_repo="https://github.com/wikimedia/wikipedia-ios.git", source_subdir="app/src",
        scope_rule=(ScopeRule("LoginActivity", "sign_in", "the login screen"),),
        sites=("wikipedia.org", "wikimedia.org"), snapshot="wiki-clean", own=False)


def test_an_app_needs_only_an_id_a_name_and_one_package() -> None:
    app = one(minimal())
    assert (app.kind, app.framework, app.account) == ("app", Framework.NATIVE, "optional")
    assert app.ios_bundle == app.android_repo == app.ios_repo == app.source_subdir == ""
    assert app.scope_rule == ()
    assert app.sites == ()
    assert app.snapshot == ""


def test_an_ios_only_app_needs_no_android_package() -> None:
    app = one(minimal(android_package="", ios_bundle='"com.example.Demo"'))
    assert app.package(Platform.IOS) == "com.example.Demo"
    assert app.package(Platform.ANDROID) == ""


def test_apps_from_your_own_file_are_marked_as_yours() -> None:
    assert one(minimal(), own=True).own
    assert not one(minimal(), own=False).own


def test_a_file_without_apps_has_none() -> None:
    assert parse_catalog("", own=False, where="x") == ()
    assert parse_catalog("# nothing yet\n", own=False, where="x") == ()


def test_several_apps_are_read_in_order() -> None:
    text = minimal() + minimal(id='"other"', android_package='"com.example.other"')
    assert [a.id for a in parse_catalog(text, own=False, where="x")] == ["demo", "other"]


def test_read_catalog_reads_your_file_as_your_own(tmp_path: Path) -> None:
    path = tmp_path / "apps.toml"
    path.write_text(minimal(), encoding="utf-8")
    (app,) = read_catalog(path)
    assert app.own
    assert app.id == "demo"


def test_read_catalog_of_a_missing_file_is_empty(tmp_path: Path) -> None:
    assert read_catalog(tmp_path / "apps.toml") == ()


def test_read_catalog_errors_name_the_file(tmp_path: Path) -> None:
    path = tmp_path / "apps.toml"
    path.write_text("[[app]]\nid = 'Bad Id'\n", encoding="utf-8")
    with pytest.raises(ConfigError, match=str(path)):
        read_catalog(path)


# ---- each mistake gets a clear error ---------------------------------------------------

def test_text_that_is_not_toml_says_so() -> None:
    bad("[[app]\nid = ", "test.toml is not valid TOML")


@pytest.mark.parametrize("text", ["app = 5", "app = [1, 2]", "[app]\nid = 'x'"])
def test_apps_not_written_as_a_list_of_tables_say_how_to_write_them(text: str) -> None:
    bad(text, r"each app starts with \[\[app\]\]")


def test_an_unknown_field_is_named_with_the_known_ones() -> None:
    bad(minimal(colour='"red"'), r"app 'demo' has unknown fields \['colour'\]; known fields")


def test_own_cannot_be_set_from_a_file() -> None:
    bad(minimal(own="true"), r"unknown fields \['own'\]")


@pytest.mark.parametrize("value", ["", '"Demo"', '"has space"', '"-lead"', "5", '"a_b"'])
def test_an_id_must_be_lower_case_letters_digits_and_dashes(value: str) -> None:
    bad(minimal(id=value), "every app needs an id of lower-case letters, digits and dashes")


def test_an_app_needs_a_name() -> None:
    bad(minimal(name='""'), "app 'demo' needs a name")
    bad(minimal(name=""), "app 'demo' needs a name")


def test_an_app_needs_a_package_on_some_platform() -> None:
    bad(minimal(android_package=""), "app 'demo' needs android_package or ios_bundle")


@pytest.mark.parametrize("value", ['"demo"', '"com.example; rm -rf /"', '"1com.x"',
                                   '"com..x"', "42"])
def test_a_package_must_look_like_one(value: str) -> None:
    bad(minimal(android_package=value), "android_package must look like com.example.app")
    bad(minimal(ios_bundle=value), "ios_bundle must look like com.example.app")


@pytest.mark.parametrize("name", ["name", "kind", "account", "android_repo", "ios_repo",
                                  "source_subdir", "snapshot"])
def test_text_fields_must_be_text(name: str) -> None:
    bad(minimal(**{name: "3"}), f"app 'demo': {name} is text in quotes")


def test_account_is_one_of_the_three() -> None:
    for account in ("none", "optional", "required"):
        assert one(minimal(account=f'"{account}"')).account == account
    bad(minimal(account='"sometimes"'), "account 'sometimes'; allowed: none, optional, required")


@pytest.mark.parametrize("subdir", ["/etc", "../outside", "app/../../x", "app\\\\src"])
def test_source_subdir_must_stay_inside_the_repository(subdir: str) -> None:
    bad(minimal(source_subdir=f'"{subdir}"'), "source_subdir is a folder inside the app's")


def test_sites_must_be_a_list_of_text() -> None:
    bad(minimal(sites='"acme.example"'), "sites is a list")
    bad(minimal(sites="[1]"), "sites is a list")


# ---- frameworks ------------------------------------------------------------------------

@pytest.mark.parametrize(("written", "framework"), [
    ('"flutter"', Framework.FLUTTER), ('"React Native"', Framework.REACT_NATIVE),
    ('"react_native"', Framework.REACT_NATIVE), ('" SwiftUI "', Framework.SWIFTUI),
    ('"Compose Multiplatform"', Framework.COMPOSE_MULTIPLATFORM),
    ('"native-compose"', Framework.NATIVE_COMPOSE), ('"UIKit"', Framework.UIKIT)])
def test_a_framework_is_read_whatever_its_case_spaces_or_underscores(
        written: str, framework: Framework) -> None:
    assert one(minimal(framework=written)).framework is framework


@pytest.mark.parametrize("value", ['"xamarin"', "3", '""'])
def test_an_unknown_framework_names_the_choices(value: str) -> None:
    bad(minimal(framework=value), "app 'demo' has framework .*; allowed: native, native-views")


def test_framework_parse_names_where_and_which_app() -> None:
    with pytest.raises(ConfigError, match=r"apps\.toml: app 'x' has framework 'qt'"):
        Framework.parse("qt", "apps.toml", "x")
    assert Framework.parse("Native") is Framework.NATIVE


# ---- scope rules -----------------------------------------------------------------------

def rule(pattern: str = '"Login"', scope: str = '"sign_in"', why: str = '"login"',
         extra: str = "") -> str:
    parts = [f"pattern = {pattern}" if pattern else "", f"scope = {scope}" if scope else "",
             f"why = {why}" if why else "", extra]
    return minimal() + "[[app.scope_rule]]\n" + "".join(p + "\n" for p in parts if p)


def test_each_known_scope_is_accepted() -> None:
    for scope in ("sign_in", "internal", "safety"):
        (r,) = one(rule(scope=f'"{scope}"')).scope_rule
        assert r.scope == scope


def test_several_scope_rules_keep_their_order() -> None:
    text = rule() + '[[app.scope_rule]]\npattern = "debug"\nscope = "internal"\nwhy = "dev"\n'
    assert [r.pattern for r in one(text).scope_rule] == ["Login", "debug"]


def test_a_scope_rule_with_an_unknown_scope_names_the_allowed_ones() -> None:
    bad(rule(scope='"payments"'), "scope_rule scope 'payments'; allowed: sign_in, internal")


def test_a_scope_rule_pattern_must_compile() -> None:
    bad(rule(pattern='"Login("'), r"scope_rule pattern 'Login\(' is not a valid pattern")


@pytest.mark.parametrize("text", [rule(why=""), rule(extra='note = "x"'), rule(scope="3")])
def test_a_scope_rule_has_exactly_a_pattern_a_scope_and_a_why_in_quotes(text: str) -> None:
    bad(text, "each scope_rule has a pattern, a scope and a why")


def test_scope_rules_written_as_one_table_must_be_a_list() -> None:
    bad(minimal(scope_rule='{ pattern = "x", scope = "internal", why = "y" }'),
        "scope_rule is a list")


def test_a_scope_rule_that_is_not_a_table_is_refused() -> None:
    bad(minimal(scope_rule='["Login"]'), "each scope_rule has a pattern")


def test_two_apps_with_one_id_are_refused() -> None:
    bad(minimal() + minimal(android_package='"com.example.two"'),
        "two apps have the id 'demo'; each id is used once")


# ---- the app itself --------------------------------------------------------------------

def test_package_and_repo_follow_the_platform() -> None:
    app = one(WIKIPEDIA)
    assert app.package(Platform.ANDROID) == "org.wikipedia"
    assert app.package(Platform.IOS) == "org.wikimedia.wikipedia"
    assert app.repo(Platform.ANDROID) == "wikimedia/apps-android-wikipedia"
    assert app.repo(Platform.IOS).startswith("https://")


def test_source_hosts_come_from_urls_and_ssh_addresses_once_each() -> None:
    app = one(minimal(android_repo='"git@github.com:acme/android.git"',
                      ios_repo='"https://github.com/acme/ios"'))
    assert app.source_hosts() == ("github.com",)
    app = one(minimal(android_repo='"ssh://git@gitlab.example:22/a/b"',
                      ios_repo='"git@bitbucket.org:a/b.git"'))
    assert app.source_hosts() == ("gitlab.example", "bitbucket.org")


def test_short_github_names_mean_github_and_folders_have_no_host() -> None:
    assert one(WIKIPEDIA).source_hosts() == ("github.com",)
    # "owner/name" is GitHub's short form: research must keep off github.com for it too
    assert one(minimal(android_repo='"acme/app"', ios_repo='"/src/app"')).source_hosts() \
        == ("github.com",)
    assert one(minimal(ios_repo='"/src/app"')).source_hosts() == ()
    assert one(minimal()).source_hosts() == ()


def test_platforms_have_labels_and_each_other() -> None:
    assert Platform("android").label == "Android"
    assert Platform.IOS.label == "iOS"
    assert Platform.ANDROID.other is Platform.IOS
    assert Platform.IOS.other is Platform.ANDROID


# ---- looking an app up -----------------------------------------------------------------

APPS = parse_catalog(WIKIPEDIA + minimal(), own=False, where="x")


@pytest.mark.parametrize("key", ["wikipedia", "Wikipedia", " WIKIPEDIA ", "org.wikipedia",
                                 "ORG.WIKIMEDIA.WIKIPEDIA"])
def test_an_app_is_found_by_id_name_or_package_in_any_case(key: str) -> None:
    assert find_in(APPS, key).id == "wikipedia"


def test_an_unknown_app_lists_the_known_ids() -> None:
    with pytest.raises(ConfigError, match="unknown app 'maps'; known apps: wikipedia, demo"):
        find_in(APPS, "maps")


def test_an_empty_key_does_not_match_an_app_without_an_ios_bundle() -> None:
    with pytest.raises(ConfigError, match="unknown app"):
        find_in(APPS, "")
