# Contributing

Thanks for helping! Other tools stand on this package, so keep it small, plain and slow
to change.

## 🚀 Set up and check

```bash
make setup     # a virtual environment with the dev tools
make check     # ruff, mypy (strict) and pytest: what CI runs
```

## 🧩 Rules between the parts

Each part may use only the parts below it. `tests/test_architecture.py` fails if one
reaches further.

| Part | May use |
|---|---|
| `errors`, `screen`, `imaging`, `stopping`, `files` | nothing |
| `platform` | `screen`, `errors` |
| `llm` | `errors`, `imaging` |
| `catalog` | `errors` |
| `workspace` | `catalog`, `errors` |
| `book` | `errors`, `files`, `workspace` |
| `record` | `files`, `imaging`, `screen`, `workspace` |
| `testing` | `errors`, `llm`, `screen` |

Standard library only. Only `llm.claude_code` and `imaging` start other programs.

## 📦 Changing a file format

Other packages read `book.json`, `steps.jsonl` and the folder layout. Add fields. Do not
rename or remove them. If you must, say so in CHANGELOG.md under a new minor version.

## 🧪 Tests

No test may call the real `claude` or the real API. Use `journey_core.testing`.

## 🏷️ Releasing

1. Bump `__version__` in `src/journey_core/__init__.py` and `version` in CITATION.cff.
   Add a CHANGELOG entry.
2. Publish a GitHub release `vX.Y.Z`. The release workflow builds it and publishes it to
   PyPI.
