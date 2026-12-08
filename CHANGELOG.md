# Changelog

## 0.1.0 (2026-12-08)

First release, split out of [mobile-journeys](https://github.com/msr2604/mobile-journeys)
so its parts can run on their own.

- `screen`, `platform/` (Android and iOS profiles), `llm/` (Claude Code and Anthropic API
  backends behind one interface), `imaging`, `stopping`, `errors`
- `book/` (the journey list), `workspace` (the folder layout), `record` (a walk's step log)
- `catalog` (what an app is: the `[[app]]` TOML format, `parse_catalog`, `find_in`)
- `testing`: stand-ins for tests (a scripted model, a hand-moved clock, a pretend phone)
- A test that checks the rules between the parts
