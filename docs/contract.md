# 📦 Folder layout and file fields

All tools in the family share one folder layout. The output of one is the input of the next.

```text
<app>/<platform>/
├── book.json          the journey list (finder writes, walker updates)
├── events.jsonl       every change to the list, in order
├── research/          the model's raw replies
└── runs/<run>/        one walk: run.json, steps.jsonl, shots/
```

## ✍️ Write a list

```python
from pathlib import Path
from journey_core.book import BookStore, Origin, parse_ops, read_book
from journey_core.workspace import AppSpace

space = AppSpace(Path("demo/android"))
ops = parse_ops([{"op": "add", "id": "", "name": "Search for an article",
    "goal": "Read an article found by search", "entry_point": "Home",
    "steps": ["Tap Search", "Type a word", "Open a result"], "needs_first": [],
    "conditions": [], "done_when": "An article is open", "importance": 0.9,
    "needs_account": False, "reason": "", "sources": []}])
with BookStore(space) as store:
    store.open("org.wikipedia", "android").apply(ops[0], actor="me", origin=Origin.RESEARCH)
print([(j["id"], j["status"]) for j in read_book(space)["journeys"]])
```

It prints `[('search-for-an-article', 'proposed')]`. The folder now holds `book.json`,
`events.jsonl` and `.lock`. One line of `events.jsonl`:

```json
{"seq": 1, "at": "2026-12-11T00:09:00Z", "actor": "me", "kind": "added", "journey_id": "search-for-an-article", "summary": "Search for an article", "data": {"importance": 0.9, "origin": "research"}}
```

## 📘 Fields of a journey in book.json

| Field | What it holds |
|---|---|
| `id`, `name`, `goal` | a short id, a verb phrase, the user's problem |
| `entry_point`, `steps`, `done_when`, `needs_first` | where it starts, the steps, the end, what comes first |
| `importance` | 0 to 1 |
| `origin` | `research` (public pages) or `explorer` (found in the app) |
| `status` | `proposed`, `walking`, `completed`, `unverified`, `partial`, `blocked`, `not_found`, `out_of_scope`, `removed` |
| `conditions` | `{kind, detail}`; kind is `region`, `account_type`, `feature_flag`, `hardware`, `paid_tier` or `platform` |
| `evidence` | `{note, source, quote, page_date, platform, checked}`; `checked` is `found`, `not_found`, `unreachable`, `blocked` or empty |
| `seen_by` | the searches that found it, like `r1:everyday` |
| `shots`, `run_id`, `outcome`, `stopped_by`, … | filled in by a walk |

The top level holds `schema`, `app`, `platform`, `phase`, `seq`, `counts` and `journeys`.

## 🎧 What a screen reader said: `heard`

`journey_core.heard` holds one listen to one screen, as `journey-walker listen` writes it:

```json
{"reader": "TalkBack 17.0.0", "platform": "android",
 "stops": [{"text": "Search Wikipedia, Button", "hint": "Double-tap to activate"}],
 "ended": "came back to the start"}
```

`ended` is one of `came back to the start` (the whole screen), `no new stop`, `stop limit`
or `nothing heard`. `heard_from_dict` refuses anything else.

## 🔒 Promises

- `book.json` is written whole, then renamed into place. A reader never sees half a file.
- One writer at a time: a second `BookStore` on the same folder gets a `ConfigError`.
- Fields are added, never renamed or removed.
