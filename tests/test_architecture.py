"""The package's parts and the one-way rules between them.

Layers, lowest first. A part may use the parts listed for it and nothing else:

- base: `errors`, `screen`, `imaging`, `stopping`, `files` (they use nothing)
- built on the base: `platform` (screen), `llm` (errors, imaging), `catalog` (errors)
- the folder layout and the journey list: `workspace` (catalog), `book` (errors, files, workspace)
- the record of one walk, step by step: `record` (files, imaging, screen, workspace)
- edges: `testing` (stand-ins for tests), the package's `__init__` and `__main__`
"""

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "src" / "journey_core"
PACKAGE = "journey_core"

ALLOWED: dict[str, set[str]] = {
    "errors": set(),
    "screen": set(),
    "imaging": set(),
    "stopping": set(),
    "files": set(),
    "platform": {"errors", "screen"},
    "llm": {"errors", "imaging"},
    "catalog": {"errors"},
    "workspace": {"catalog", "errors"},
    "book": {"errors", "files", "workspace"},
    "record": {"files", "imaging", "screen", "workspace"},
    "testing": {"errors", "llm", "screen"},
    "__init__": set(),
    "__main__": {"__init__"},
}


def _part(path: Path) -> str:
    rel = path.relative_to(ROOT).with_suffix("").parts
    return rel[0]


def _uses(path: Path) -> set[str]:
    used: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module:
            bits = node.module.split(".")
            if bits[0] != PACKAGE:
                continue
            if len(bits) > 1:
                used.add(bits[1])
            else:  # `from journey_core import x`: a part, or a name from __init__
                for alias in node.names:
                    used.add(alias.name if (ROOT / alias.name).exists()
                             or (ROOT / f"{alias.name}.py").exists() else "__init__")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                bits = alias.name.split(".")
                if bits[0] == PACKAGE:
                    used.add(bits[1] if len(bits) > 1 else "__init__")
    return used


def test_every_part_has_a_rule() -> None:
    parts = {_part(p) for p in ROOT.rglob("*.py")}
    assert parts == set(ALLOWED), sorted(parts ^ set(ALLOWED))


def test_parts_use_only_what_their_layer_allows() -> None:
    wrong = []
    for path in sorted(ROOT.rglob("*.py")):
        me = _part(path)
        extra = _uses(path) - ALLOWED[me] - {me}
        if extra:
            wrong.append(f"{path.relative_to(ROOT)} uses {sorted(extra)}")
    assert not wrong, "\n".join(wrong)


def test_android_and_ios_profiles_do_not_know_each_other() -> None:
    for path, other in ((ROOT / "platform" / "android.py", "ios"),
                        (ROOT / "platform" / "ios.py", "android")):
        text = path.read_text(encoding="utf-8")
        assert f"platform.{other}" not in text, f"{path.name} uses the {other} profile"


def test_the_package_needs_nothing_outside_the_standard_library() -> None:
    outside = set()
    for path in ROOT.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                     else [node.module] if isinstance(node, ast.ImportFrom)
                     and node.module and node.level == 0 else [])
            for name in names:
                top = name.split(".")[0]
                if top != PACKAGE and top not in sys.stdlib_module_names:
                    outside.add(top)
    assert not outside, sorted(outside)


def test_every_folder_says_what_it_takes_gives_and_depends_on() -> None:
    for folder in sorted(p for p in ROOT.iterdir() if (p / "__init__.py").exists()):
        text = (folder / "README.md").read_text(encoding="utf-8")
        for row in ("**Takes in**", "**Gives back**", "**Depends on**"):
            assert row in text, f"{folder.name}/README.md lacks {row}"


STARTS_PROGRAMS = ("subprocess", "pty", "multiprocessing", "asyncio")


def test_only_the_model_adapter_and_the_picture_shrinker_start_other_programs() -> None:
    """`claude` (the model on a plan) and macOS's `sips` (when Pillow is missing) are the
    only programs this package ever starts."""
    starters = set()
    for path in ROOT.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        names |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        if any(n.split(".")[0] in STARTS_PROGRAMS for n in names):
            starters.add(".".join(path.relative_to(ROOT).with_suffix("").parts))
    assert starters <= {"llm.claude_code", "imaging"}, starters
    assert "llm.claude_code" in starters
