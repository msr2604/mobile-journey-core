# Changelog

## Unreleased

- The family picture shows mobile-app-depot too, and the README links to a map that says
  which package to use when.

## 0.1.4 (2026-12-22)

- **`Element.hidden`: what an app keeps from screen readers.** A closed side menu or the
  page behind a panel is in Android's full screen dump, though TalkBack never stops there.
  `uiautomator.mark_hidden` finds those elements with a second, compressed dump.
- **A platform says what its screens cannot tell.** `PlatformProfile.tells_focus` is False
  on iOS, where keyboard focus is a guess from the kind of control. `drawn_text` gives the
  words an element draws: on iOS a text's words are its label.
  `system_parts` names the controls iOS itself draws inside an app, and
  `reads_in_list_order` is False there: VoiceOver goes by where things are.
- **`texts_of(spoken=False)`: a plain picture's file name is not a word on the screen.** On
  iOS "ladybug.fill" or "profile-retry" was handed on as the app's own wording.
  And a page with a search box is read whole: the box alone made iOS look like a platform
  that gives its words as text, and every other word on the page was left out.

## 0.1.3 (2026-12-11)

- **New: `journey_core.heard`.** What a real screen reader said on one screen: its stops
  (text and hint) and how the listen ended. Written by `journey-walker listen`, read by
  the accessibility lens.

## 0.1.2 (2026-12-10)

- **Journey names in any script.** 0.1.1 kept the letters of other scripts but dropped the
  marks that belong to them, so two Hindi or Thai names that differ by a vowel sign were
  still taken for one journey. They are kept now. A name with no letter at all (only
  emoji) is its own name, never an empty one.
- **Ids for such names stay put.** A journey whose name has no Latin letter or digit used
  to get "journey", "journey-2"... by the order it was added. It now gets "j-" and a short
  fingerprint of its name, the same whenever the list is built.
- **New: `journey_core.platform.uiautomator`.** Reads the file `adb shell uiautomator dump`
  writes (`parse`, `screen_from_dump`), so any tool can judge a screen it did not capture.
- **The API backend says what is missing at once.** `make_llm("api", ...)` raises a clear
  error when Anthropic's library or the key is not there, before any work starts. Its
  notes no longer call it stricter than the plan backend: it blocks a fixed list of copy
  services, fewer than the plan's hook catches.
- **Research does not fetch private addresses.** On the plan backend the fetch hook now
  refuses loopback, private, link-local and local-only hosts, told from how they are
  written (nothing is looked up).
- An event whose text holds an unusual line-ending character is no longer lost when the
  log is read back.
- A screenshot sent as it came is labelled as what it is (a small JPEG was labelled PNG).
- `name_key` is exported from `journey_core.book`.

## 0.1.1 (2026-12-09)

- New: `journey_core.llm.backend_from()` and `make_llm()` pick between the Claude plan and
  the Anthropic API the same way for every tool (`--backend`, else `JOURNEY_BACKEND`,
  else the plan).
- Journey names written in other scripts (Hindi, Japanese, Arabic...) are no longer all
  taken for one journey.
- Removed, because nothing used them: `PlatformProfile.has_back_button` and the
  `journey-core` command.

Fixes from a review. Tools built on 0.1.0 keep working.

From a third review:

- "No account needed" is read the right way round: "cannot be done without an account",
  "no, this requires an account" and "no way past the sign-in screen" keep a journey out
  of scope.
- If the event log cannot be written, `book.json` is put back as it was, so the list on
  disk, the book in memory and the log's numbers agree.
- A damaged `book.json` is a plain error when it is read: evidence or shots that are not
  objects, a name or other text field that is a number, an empty id or name, and two
  journeys with one id. `BookStore.open` refuses a list of another app or platform.
- The plan's limit printed as plain text stops the run; an answer that only mentions a
  "limit reached" (an app's download limit) is an answer.
- Variant screenshots are named as the dashboard serves them (`font=1.3x` ->
  `font-1-3x`), and `SHOT_PATH` no longer accepts a trailing newline.
- `Workspace.checkout` leaves a query or fragment out of the folder name.
- `Book.absorb` saves and logs the merge at once.
- The API backend blocks archive, translation and reader copy services whole while any
  site is blocked (it cannot run the plan's hook, which looks inside the address).
- `read_shot`, `read_tree` and `read_probe` never read a file outside the run folder.
- `importance` NaN, infinity or true counts as 0. `PGPASSWORD`, `SECRETKEY` and other
  run-together secret names are kept from the model call. `read_events` reads the end of
  the log, not all of it (a limit of 0 still reads all).

- Research's site guard also refuses copies of a blocked page: an address carried in the
  query or fragment (`?u=https://github.com/...`, percent-encoded too) and Google
  Translate's `github-com.translate.goog` form. A mention like `?ref=github.com` still passes.
- `testing.PNG` is a real picture (a blank white 1080 by 2400 screen), not a PNG header
  with nothing after it, so checks that read pixels see a screen, not a broken file. The
  fake phone shows `testing.DARK_PNG`, near black, while its night mode is on.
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

From a second review:

- App ids and package names are matched whole and in ASCII only: a trailing newline or a
  non-ASCII letter no longer gets through to the phone's shell.
- `App.source_hosts()` counts GitHub's short form (`owner/name`) as `github.com`.
- An update with `needs_account: false` brings an out-of-scope journey back only when its
  reason says no account is needed ("without an account", "works as a guest"), not when
  it only mentions an account ("shows the account name").
- A page cited for two quotes keeps both; before, the second quote was dropped.
- A save that fails (a full disk) puts the book back as it is on disk and re-raises, so
  memory never runs ahead of the file. A saved `steps` or `seen_by` that is not a list of
  texts is damage, not one step per letter.
- The umask is read once, under a lock: another thread no longer sees it cleared to 0.
- `run.json` carries `"schema": 1` for the run folder's layout; `RunRecord.from_dict`
  reads it back. Run and walk folders never start with a dot, and screenshots in a folder
  with a dot in its name (`2026-12-09.retry`) can be served.
- The atomic file helpers moved to `journey_core.files`, below `book` and `record`;
  `journey_core.book` still exports them.
- `OPS_SCHEMA`'s docstring says it is always one property of an object, never the root.
- Tests for `mark_seen`, `absorb`, `set_checks`, `fix_quote` and the lock conflict.

## 0.1.0 (2026-12-08)

First release, split out of [mobile-journeys](https://github.com/msr2604/mobile-journeys)
so its parts can run on their own.

- `screen`, `platform/` (Android and iOS profiles), `llm/` (Claude Code and Anthropic API
  backends behind one interface), `imaging`, `stopping`, `errors`
- `book/` (the journey list), `workspace` (the folder layout), `record` (a walk's step log)
- `catalog` (what an app is: the `[[app]]` TOML format, `parse_catalog`, `find_in`)
- `testing`: stand-ins for tests (a scripted model, a hand-moved clock, a pretend phone)
- A test that checks the rules between the parts
