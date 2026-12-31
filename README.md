# mobile-journey-core

[![ci](https://github.com/msr2604/mobile-journey-core/actions/workflows/ci.yml/badge.svg)](https://github.com/msr2604/mobile-journey-core/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](https://github.com/msr2604/mobile-journey-core/blob/main/LICENSE)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25076649.svg)](https://doi.org/10.5281/zenodo.25076649)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://github.com/msr2604/mobile-journey-core/blob/main/CONTRIBUTING.md)

The shared pieces of the mobile-journeys tools: the journey list, the folder layout, a small
model interface, and what a phone screen is. Standard library only.

![The family: mobile-journeys uses the journey finder, the journey walker, the accessibility lens, the screen graph and the app depot; the finder, the walker and the lens stand on mobile-journey-core, and the other two stand alone](https://raw.githubusercontent.com/msr2604/mobile-journey-core/main/docs/images/family.svg)

Which one do you need? See [the map](https://github.com/msr2604/mobile-journeys/blob/main/docs/ARCHITECTURE.md#-the-packages).

## 🚀 Start

```bash
pip install mobile-journey-core
```

Ask what a platform calls things. This runs offline:

```python
from journey_core.platform import profile_for

android = profile_for("android")
print(android.short_id("org.wikipedia:id/search"), android.touch_target)
```

It prints `search 48`. A longer example that writes a journey list is in
[docs/contract.md](https://github.com/msr2604/mobile-journey-core/blob/main/docs/contract.md).

## 📥 Input → 📤 Output

| | What |
|---|---|
| **You give it** | journey changes; an `[[app]]` TOML file; a `uiautomator dump` XML; a model request |
| **It gives back** | `book.json` + `events.jsonl`; screen elements; a model answer that matches your JSON schema |
| **It needs** | Python 3.12+. For model calls only: `claude` signed in to a Claude plan, or an API key |

## 🧩 Use it in code

Ask a model. This uses your Claude Code login:

```python
from journey_core.llm import Request, ask_with_retry, backend_from, make_llm

llm = make_llm(backend_from(), "claude-opus-5-5", "medium")   # "plan" unless you set it
reply = ask_with_retry(llm, Request(
    system="You name colours.", prompt="What colour is a ripe banana?",
    schema={"type": "object", "required": ["colour"], "additionalProperties": False,
            "properties": {"colour": {"type": "string"}}}))
print(reply.data["colour"], reply.cost_usd)
```

## 📚 More

- [contract.md](https://github.com/msr2604/mobile-journey-core/blob/main/docs/contract.md): the folder layout and file fields (and `heard`, what a real screen reader said)
- [model-backends.md](https://github.com/msr2604/mobile-journey-core/blob/main/docs/model-backends.md): the two ways to call the model
- [what-leaves-your-machine.md](https://github.com/msr2604/mobile-journey-core/blob/main/docs/what-leaves-your-machine.md) and [responsible-use.md](https://github.com/msr2604/mobile-journey-core/blob/main/docs/responsible-use.md)
- Parts: [book](https://github.com/msr2604/mobile-journey-core/blob/main/src/journey_core/book/README.md), [llm](https://github.com/msr2604/mobile-journey-core/blob/main/src/journey_core/llm/README.md), [platform](https://github.com/msr2604/mobile-journey-core/blob/main/src/journey_core/platform/README.md); the rules between them in [CONTRIBUTING.md](https://github.com/msr2604/mobile-journey-core/blob/main/CONTRIBUTING.md)

## 🤝 Help

Questions and bugs: [open an issue](https://github.com/msr2604/mobile-journey-core/issues). Security: [SECURITY.md](https://github.com/msr2604/mobile-journey-core/blob/main/SECURITY.md). Changing the code: [CONTRIBUTING.md](https://github.com/msr2604/mobile-journey-core/blob/main/CONTRIBUTING.md).
Using it? [Tell us with this short form](https://github.com/msr2604/mobile-journey-core/issues/new?template=using-this.yml); tick the box to be added to [ADOPTERS.md](https://github.com/msr2604/mobile-journey-core/blob/main/ADOPTERS.md).

## 📜 Licence

Apache-2.0 ([LICENSE](https://github.com/msr2604/mobile-journey-core/blob/main/LICENSE), [NOTICE](https://github.com/msr2604/mobile-journey-core/blob/main/NOTICE)). To cite it, use GitHub's **Cite this repository** button ([CITATION.cff](https://github.com/msr2604/mobile-journey-core/blob/main/CITATION.cff)) or the DOI [10.5281/zenodo.25076649](https://doi.org/10.5281/zenodo.25076649).
Author: Mayuresh Raut ([ORCID 0009-0009-4209-4029](https://orcid.org/0009-0009-4209-4029)).
App names are the trademarks of their owners; this project is not affiliated with them.
