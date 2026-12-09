# Changelog

## 0.1.1 (unreleased)

Fixes from a review. Nothing public was removed, so tools built on 0.1.0 keep working.

- Research's site guard also refuses copies of a blocked page: an address carried in the
  query or fragment (`?u=https://github.com/...`, percent-encoded too) and Google
  Translate's `github-com.translate.goog` form. A mention like `?ref=github.com` still passes.
- Shrinking a screenshot with `sips` (no Pillow) never makes a small one bigger.
- A damaged `book.json` gives a plain `ConfigError` naming what is wrong, not a
  `KeyError`. The file now carries `"schema": 1`; files without it still read.
- `AppSpace.walk("..")` and `run("..")` are refused instead of pointing at the app's folder.
- Saved files get normal permissions (0644 under the usual umask), are synced to disk
  before the rename, and the folder is synced after it.
- The Claude Code backend keeps `CLAUDE_CONFIG_DIR`, and the secret filter matches whole
  name parts (`GITHUB_TOKEN`, `DB_PASSWORD`) so `MONKEY_BUSINESS` is kept.
- A new journey with importance 0 gets the default importance, as an update already did.
- File locking loads `fcntl` only when needed and uses `msvcrt` on Windows, so the package
  imports there.
- `ask_with_retry` waits before trying again (2 s, then doubling) for the real backends.
- The API backend prices dated model ids as their model, and logs once when a model has no
  known price instead of quietly counting its tokens as free.
- `profile_for` raises `UnknownPlatformError`, both a `ConfigError` and a `ValueError`.
- `read_probe` treats an unreadable or non-object file as missing, like `read_tree`.
- `read_tree` returns None for a tree that is valid JSON but not a screen. `read_steps`
  skips a last line cut mid-character, and any line that is not an object, instead of
  failing on the whole log.
- `Book.get` takes the lock. `check_ids` takes a `hint` naming where a tool shows ids.
- Docs no longer name mobile-journeys' internal modules or commands.
- More tests: the site guard, imaging, workspace, book loading, `record`, `platform`,
  `catalog`, `screen`.

## 0.1.0 (2026-12-08)

First release, split out of [mobile-journeys](https://github.com/msr2604/mobile-journeys)
so its parts can run on their own.

- `screen`, `platform/` (Android and iOS profiles), `llm/` (Claude Code and Anthropic API
  backends behind one interface), `imaging`, `stopping`, `errors`
- `book/` (the journey list), `workspace` (the folder layout), `record` (a walk's step log)
- `catalog` (what an app is: the `[[app]]` TOML format, `parse_catalog`, `find_in`)
- `testing`: stand-ins for tests (a scripted model, a hand-moved clock, a pretend phone)
- A test that checks the rules between the parts
