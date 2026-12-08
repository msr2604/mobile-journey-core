# Contributing

Thanks for helping! 🙌 This package is the shared floor every other mobile-journeys tool
stands on, so the bar is: small, plain, and slow to change.

## Set up and check

```bash
make setup     # a virtual environment with the dev tools
make check     # lint (ruff), types (mypy, strict) and tests (pytest): what CI runs
```

## The rules between the parts

Lowest first. A part may use only the parts listed for it; `tests/test_architecture.py`
fails if one reaches further.

| Part | May use |
|---|---|
| `errors`, `screen`, `imaging`, `stopping` | nothing |
| `platform` | `screen` |
| `llm` | `errors`, `imaging` |
| `catalog` | `errors` |
| `workspace` | `catalog` |
| `book` | `errors`, `workspace` |
| `record` | `book`, `imaging`, `screen`, `workspace` |
| `testing` | `errors`, `llm`, `screen` |

Two more rules: the standard library only (Pillow and the Anthropic SDK are optional and
loaded by name), and only `llm.claude_code` and `imaging` start other programs.

## Changing a file format

`book.json`, `steps.jsonl` and the folder layout are read by other packages. Add fields;
do not rename or remove them. If you must, say so in CHANGELOG.md under a new minor
version.

## Releasing

1. Bump `__version__` in `src/journey_core/__init__.py`, `version` in CITATION.cff, and
   add a CHANGELOG entry.
2. Create a GitHub release `vX.Y.Z`; the release workflow builds and publishes to PyPI
   after a maintainer approves it.
