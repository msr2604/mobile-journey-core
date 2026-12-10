# mobile-journey-core

[![ci](https://github.com/msr2604/mobile-journey-core/actions/workflows/ci.yml/badge.svg)](https://github.com/msr2604/mobile-journey-core/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](https://github.com/msr2604/mobile-journey-core/blob/main/LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://github.com/msr2604/mobile-journey-core/blob/main/CONTRIBUTING.md)

**The shared language of the mobile-journeys tools. 🧩 What a screen is, what a journey
is, how to ask a model, and where everything is kept on disk.**

You rarely install this on its own. It is the small, boring, dependable piece that lets
the finder, the walker and the accessibility lens each run alone and still hand their
work to one another. Standard library only.

![The family: mobile-journeys uses the journey finder, the screen graph, the journey walker and the accessibility lens; the finder, the walker and the lens all stand on mobile-journey-core](https://raw.githubusercontent.com/msr2604/mobile-journey-core/main/docs/images/family.svg)

## The family

| Package | Takes in | Gives back |
|---|---|---|
| 🔎 [mobile-journey-finder](https://github.com/msr2604/mobile-journey-finder) | an app (`app.toml`) | a journey list (`book.json`) |
| 🗺️ [mobile-screen-graph](https://github.com/msr2604/mobile-screen-graph) | the app's source code | screens and paths |
| 🚶 [mobile-journey-walker](https://github.com/msr2604/mobile-journey-walker) | a journey list | walked steps and screenshots (`runs/<run>/`) |
| ♿ [mobile-a11y-lens](https://github.com/msr2604/mobile-a11y-lens) | a screenshot or a walked journey | accessibility findings |
| 🧭 [mobile-journeys](https://github.com/msr2604/mobile-journeys) | an app name | all of the above, plus a live dashboard |

They all read and write **one folder layout**, so the output of one is the input of the
next. That folder is the standard input:

```text
<app>/<platform>/
├── book.json          the journey list            (finder writes, walker updates)
├── events.jsonl       every change to the list, in order
├── research/          the model's raw replies, for checking later
└── runs/<run>/        one walk                     (walker writes, lens reads)
    ├── run.json       what the walk was
    ├── steps.jsonl    one line per step: the screen, the move, the result
    └── shots/         a screenshot per step
```

## What is inside

| Part | What it holds |
|---|---|
| [`screen`](https://github.com/msr2604/mobile-journey-core/blob/main/src/journey_core/screen.py) | `Element` and `Observation`: one screen, as plain data |
| [`platform/`](https://github.com/msr2604/mobile-journey-core/blob/main/src/journey_core/platform/README.md) | what differs from Android to iOS: system packages, kinds of control |
| [`llm/`](https://github.com/msr2604/mobile-journey-core/blob/main/src/journey_core/llm/README.md) | a model behind one tiny interface: a request in, an answer matching a JSON schema out |
| [`book/`](https://github.com/msr2604/mobile-journey-core/blob/main/src/journey_core/book/README.md) | the journey list: journeys, the changes made to them, and its file |
| [`workspace`](https://github.com/msr2604/mobile-journey-core/blob/main/src/journey_core/workspace.py) | the folder layout above, in one place |
| [`record`](https://github.com/msr2604/mobile-journey-core/blob/main/src/journey_core/record.py) | the step log of one walk: written by the walker, read by everyone else |
| [`catalog`](https://github.com/msr2604/mobile-journey-core/blob/main/src/journey_core/catalog.py) | what an app is: ids, store packages, source repositories (`[[app]]` TOML) |
| [`imaging`](https://github.com/msr2604/mobile-journey-core/blob/main/src/journey_core/imaging.py), [`stopping`](https://github.com/msr2604/mobile-journey-core/blob/main/src/journey_core/stopping.py), [`errors`](https://github.com/msr2604/mobile-journey-core/blob/main/src/journey_core/errors.py) | picture shrinking, "stop when nothing new turns up", one error tree |
| [`platform/uiautomator`](https://github.com/msr2604/mobile-journey-core/blob/main/src/journey_core/platform/uiautomator.py) | reads the file `adb shell uiautomator dump` writes into a screen any tool can judge |
| [`testing`](https://github.com/msr2604/mobile-journey-core/blob/main/src/journey_core/testing.py) | stand-ins for tests: a scripted model, a hand-moved clock, a pretend phone |

The rules between the parts are checked by a test, so they cannot quietly drift:
[`tests/test_architecture.py`](https://github.com/msr2604/mobile-journey-core/blob/main/tests/test_architecture.py).

## Use it from Python

```python
from pathlib import Path

from journey_core.book import read_book
from journey_core.workspace import AppSpace

space = AppSpace(Path("wikipedia/android"))
book = read_book(space)                      # None when there is no list yet
for journey in (book or {}).get("journeys", []):
    print(journey["name"], "-", journey["status"])
```

Asking a model (it uses your Claude Code login; no API key):

```python
from journey_core.llm import ClaudeCodeLLM, Request, ask_with_retry

llm = ClaudeCodeLLM("claude-opus-5-5", "medium")
reply = ask_with_retry(llm, Request(
    system="You name colours.",
    prompt="What colour is a ripe banana?",
    schema={"type": "object", "required": ["colour"], "additionalProperties": False,
            "properties": {"colour": {"type": "string"}}}))
print(reply.data["colour"])
```

## Install

```bash
pip install mobile-journey-core
```

### Two ways to call the model

| Backend | What you need | Good for |
|---|---|---|
| `plan` (default) | The `claude` command, signed in with your Claude subscription | One person trying things out |
| `api` | `pip install "mobile-journey-core[api]"` and your key in `ANTHROPIC_API_KEY` | Teams, CI, anything a personal subscription does not cover |

Every tool in the family reads it the same way: its `--backend` flag where it has one,
else the `JOURNEY_BACKEND` environment variable, else `plan`. The `api` backend is new:
it is tested against a stand-in for the API and not yet in daily use. In code:

```python
from journey_core.llm import backend_from, make_llm

llm = make_llm(backend_from(), "claude-opus-5-5", "medium")
```

The key is never put on a command line and never written to a file by these tools.

## 👋 Using it? Tell us

If mobile-journey-core helped you, even once, please
[say so with this short form](https://github.com/msr2604/mobile-journey-core/issues/new?template=using-this.yml).
It takes a minute. Knowing who uses it, and what for, decides what gets built next. Tick
the box and you are added to [ADOPTERS.md](https://github.com/msr2604/mobile-journey-core/blob/main/ADOPTERS.md).

## 📚 How to cite

If it helps your work, please cite it. GitHub's **Cite this repository** button (on the
right of the repository page) gives the entry from
[CITATION.cff](https://github.com/msr2604/mobile-journey-core/blob/main/CITATION.cff).

Author: Mayuresh Raut ([ORCID 0009-0009-4209-4029](https://orcid.org/0009-0009-4209-4029)).

## Contributing

See [CONTRIBUTING.md](https://github.com/msr2604/mobile-journey-core/blob/main/CONTRIBUTING.md). Licensed under Apache-2.0; see [NOTICE](https://github.com/msr2604/mobile-journey-core/blob/main/NOTICE).
Made by Mayuresh Raut.
