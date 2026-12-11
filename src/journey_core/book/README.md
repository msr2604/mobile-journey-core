# book

The journey list ("book"): the one piece of state every tool shares.

| Item | What |
|---|---|
| **Holds** | every journey of one app: goal, start, steps, conditions, sources, status, screenshots |
| **Takes in** | small changes (add, update, remove) and status changes, from research and walks |
| **Gives back** | the list now (`book.json`) and every change, in order (`events.jsonl`) |
| **Depends on** | `workspace.py`, `files.py`, `errors.py` |

## Use it alone

```python
from journey_core.book import read_book, read_events

book = read_book(space)                  # space: an AppSpace, one app's folder
for journey in book["journeys"]:
    print(journey["status"], journey["name"])
for event in read_events(space, 20):     # the last 20 changes
    print(event["at"], event["actor"], event["summary"])
```

To write, open a `BookStore`: see [docs/contract.md](../../../docs/contract.md).

## Why one list

```mermaid
flowchart LR
    R["research"] -- "add, update, remove" --> B[("book.json<br/>events.jsonl")]
    B -- "journeys to walk" --> E["walk"]
    E -- "status, screenshots,<br/>journeys found in the app" --> B
    B --> V["dashboard · terminal · report"]
```

The tools never call each other. They meet only here.

| Rule `Book` keeps | Why |
|---|---|
| research cannot remove a completed journey, or one a walk saw | the app outranks a web page |
| a journey that needs an account is `out_of_scope` | walks stay signed out |
| a model's changes pass `parse_ops`, with size limits | a web page cannot write what it likes |

## Inside

`model.py` the data · `book.py` the rules · `ops.py` the changes a model may ask for ·
`store.py` saving, the lock, the event log
