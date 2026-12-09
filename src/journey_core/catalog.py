"""What an app is: its ids, stores, source repositories and the rules that scope its code.

Apps are written in TOML, one [[app]] table each. Only `id`, `name` and one package are
needed. A repository may be written as GitHub's "owner/name", any git URL (https or ssh),
or a folder on disk.
"""

import re
import tomllib
from dataclasses import dataclass, fields
from enum import StrEnum
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import urlsplit

from journey_core.errors import ConfigError

# Both are matched whole (`fullmatch`): "$" would also let a trailing newline through.
ID_RX = re.compile(r"[a-z0-9][a-z0-9-]*", re.ASCII)
# An app's name on the phone, as Android and iOS write them: ASCII letters, digits, dots,
# underscores and dashes. It is handed to the phone's shell, so nothing else gets in.
PACKAGE_RX = re.compile(r"[A-Za-z][\w-]*(\.[\w-]+)+", re.ASCII)
SCP_RX = re.compile(r"^[\w.-]+@([\w.-]+):")         # git@host:org/repo.git
SHORT_RX = re.compile(r"[\w.-]+/[\w.-]+", re.ASCII)  # owner/name: a repository on GitHub
GITHUB = "github.com"
ACCOUNTS = ("none", "optional", "required")
RULE_SCOPES = ("sign_in", "internal", "safety")     # what a scope_rule may rule
OPTIONAL = {"kind": "app", "framework": "native", "account": "optional", "ios_bundle": "",
            "android_package": "", "android_repo": "", "ios_repo": "", "source_subdir": ""}
TEXT_FIELDS = ("name", "kind", "account", "android_repo", "ios_repo", "source_subdir",
               "snapshot")


class Platform(StrEnum):
    ANDROID = "android"
    IOS = "ios"

    @property
    def label(self) -> str:
        return {"android": "Android", "ios": "iOS"}[self.value]

    @property
    def other(self) -> "Platform":
        return Platform.IOS if self is Platform.ANDROID else Platform.ANDROID


class Framework(StrEnum):
    """How an app's screens are built: which toolkit readers count them (mobile-screen-graph).
    `native` is the platform's own toolkits together: views and Compose on Android, UIKit
    and SwiftUI on iOS."""

    NATIVE = "native"
    NATIVE_VIEWS = "native-views"
    NATIVE_COMPOSE = "native-compose"
    UIKIT = "uikit"
    SWIFTUI = "swiftui"
    FLUTTER = "flutter"
    REACT_NATIVE = "react-native"
    COMPOSE_MULTIPLATFORM = "compose-multiplatform"

    @classmethod
    def parse(cls, value: object, where: str = "catalog.toml", label: str = "?") -> "Framework":
        """A framework as written in a catalog. Case, spaces and underscores do not count
        ("React Native", "react_native"); anything else is an error naming the choices."""
        written = "-".join(str(value).strip().lower().replace("_", " ").split())
        try:
            return cls(written)
        except ValueError:
            allowed = ", ".join(f.value for f in cls)
            raise ConfigError(f"{where}: app {label!r} has framework {value!r}; allowed: "
                              f"{allowed}") from None


@dataclass(frozen=True, slots=True)
class ScopeRule:
    """A reviewed, app-specific scope rule (see catalog.toml)."""

    pattern: str
    scope: str
    why: str


@dataclass(frozen=True, slots=True)
class App:
    id: str
    name: str
    kind: str
    framework: Framework
    account: str
    android_package: str
    ios_bundle: str
    android_repo: str
    ios_repo: str
    source_subdir: str = ""
    scope_rule: tuple[ScopeRule, ...] = ()
    sites: tuple[str, ...] = ()
    snapshot: str = ""               # the emulator snapshot this app's walks start from
    own: bool = False                # from your apps.toml, not the built-in list

    def package(self, platform: Platform) -> str:
        return self.android_package if platform is Platform.ANDROID else self.ios_bundle

    def repo(self, platform: Platform) -> str:
        return self.android_repo if platform is Platform.ANDROID else self.ios_repo

    def source_hosts(self) -> tuple[str, ...]:
        """The hosts that serve this app's source code. Research never reads them."""
        hosts = []
        for repo in (self.android_repo, self.ios_repo):
            scp = SCP_RX.match(repo)
            host = (scp.group(1) if scp else urlsplit(repo).hostname if "://" in repo
                    else GITHUB if SHORT_RX.fullmatch(repo) else "")
            if host and host not in hosts:
                hosts.append(host)
        return tuple(hosts)


def parse_catalog(text: str, *, own: bool, where: str) -> tuple[App, ...]:
    """Apps from the text of a catalog file (the [[app]] TOML format)."""
    try:
        rows = tomllib.loads(text).get("app", [])
    except tomllib.TOMLDecodeError as err:
        raise ConfigError(f"{where} is not valid TOML: {err}") from err
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ConfigError(f"{where}: each app starts with [[app]] (two pairs of brackets)")
    apps = tuple(_app(dict(row), own=own, where=where) for row in rows)
    ids = [a.id for a in apps]
    twice = sorted({i for i in ids if ids.count(i) > 1})
    if twice:
        raise ConfigError(f"{where}: two apps have the id {twice[0]!r}; each id is used once")
    return apps


def read_catalog(path: Path) -> tuple[App, ...]:
    """Your own apps from `path` (empty when the file does not exist)."""
    if not path.exists():
        return ()
    return parse_catalog(path.read_text(encoding="utf-8"), own=True, where=str(path))


def find_in(apps: tuple[App, ...], key: str) -> App:
    """Look an app up by id, name, Android package or iOS bundle (case-insensitive)."""
    want = key.strip().lower()
    for app in apps:
        names = {app.id, app.name.lower(), app.android_package.lower(), app.ios_bundle.lower()}
        if want in names - {""}:
            return app
    known = ", ".join(a.id for a in apps)
    raise ConfigError(f"unknown app {key!r}; known apps: {known}")


def _app(row: dict[str, Any], own: bool, where: str = "catalog.toml") -> App:
    label = row.get("id", "?")
    known = {f.name for f in fields(App)} - {"own"}
    unknown = set(row) - known
    if unknown:
        raise ConfigError(f"{where}: app {label!r} has unknown fields {sorted(unknown)}; "
                          f"known fields: {sorted(known)}")
    if not isinstance(row.get("id"), str) or not ID_RX.fullmatch(row["id"]):
        raise ConfigError(f"{where}: every app needs an id of lower-case letters, digits "
                          f"and dashes (got {label!r})")
    if not row.get("name"):
        raise ConfigError(f"{where}: app {label!r} needs a name")
    if not row.get("android_package") and not row.get("ios_bundle"):
        raise ConfigError(f"{where}: app {label!r} needs android_package or ios_bundle")
    for name in ("android_package", "ios_bundle"):
        value = row.get(name)
        if value and not (isinstance(value, str) and PACKAGE_RX.fullmatch(value)):
            raise ConfigError(f"{where}: app {label!r}: {name} must look like "
                              f"com.example.app (got {value!r})")
    for name in TEXT_FIELDS:
        if name in row and not isinstance(row[name], str):
            raise ConfigError(f"{where}: app {label!r}: {name} is text in quotes "
                              f"(got {row[name]!r})")
    if row.get("account", OPTIONAL["account"]) not in ACCOUNTS:
        raise ConfigError(f"{where}: app {label!r} has account {row['account']!r}; allowed: "
                          f"{', '.join(ACCOUNTS)}")
    subdir = PurePosixPath(row.get("source_subdir", ""))
    if subdir.is_absolute() or ".." in subdir.parts or "\\" in str(subdir):
        raise ConfigError(f"{where}: app {label!r}: source_subdir is a folder inside the "
                          f"app's repository (got {row['source_subdir']!r})")
    rules = tuple(_rule(r, where, label) for r in _listed(row.pop("scope_rule", []),
                                                          "scope_rule", where, label))
    sites = row.pop("sites", ())
    if not isinstance(sites, list | tuple) or not all(isinstance(s, str) for s in sites):
        raise ConfigError(f"{where}: app {label!r}: sites is a list, like [\"acme.example\"]")
    sites = tuple(sites)
    framework = Framework.parse(row.pop("framework", OPTIONAL["framework"]), where, label)
    return App(**{**OPTIONAL, **row, "framework": framework}, scope_rule=rules, sites=sites,
               own=own)


def _listed(value: object, name: str, where: str, label: str) -> list[Any]:
    if not isinstance(value, list):
        raise ConfigError(f"{where}: app {label!r}: {name} is a list (got {value!r})")
    return value


def _rule(rule: object, where: str, label: str) -> ScopeRule:
    """One `scope_rule`, checked: three pieces of text, a pattern that compiles, and a
    scope the rules know."""
    if (not isinstance(rule, dict) or set(rule) != {"pattern", "scope", "why"}
            or not all(isinstance(v, str) for v in rule.values())):
        raise ConfigError(f"{where}: app {label!r}: each scope_rule has a pattern, a scope "
                          f"and a why, all in quotes (got {rule!r})")
    if rule["scope"] not in RULE_SCOPES:
        raise ConfigError(f"{where}: app {label!r}: scope_rule scope {rule['scope']!r}; "
                          f"allowed: {', '.join(RULE_SCOPES)}")
    try:
        re.compile(rule["pattern"])
    except re.error as err:
        raise ConfigError(f"{where}: app {label!r}: scope_rule pattern "
                          f"{rule['pattern']!r} is not a valid pattern: {err}") from err
    return ScopeRule(**rule)
