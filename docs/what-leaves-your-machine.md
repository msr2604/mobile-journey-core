# 📡 What leaves your machine

Core opens no network connection itself. Data leaves only when a tool asks a model.

```mermaid
flowchart LR
    T["a tool"] -- "Request" --> C["journey_core.llm"]
    C -- "plan: claude -p" --> A["Anthropic"]
    C -- "api: Messages API" --> A
    C -. "research only: web search and fetch" .-> W["public web"]
```

## 📤 Sent

| What | Where | When |
|---|---|---|
| system text and prompt | Anthropic | every call |
| screenshots | Anthropic | calls with `images` |
| searches and page reads the model picks | the public web, minus blocked sites | calls with `web=True` |

The prompt is up to the tool. The finder sends the app's name, kind and store id and the
list so far. Never sent: your Claude Code settings or memory, other keys or tokens, usage
data. (`workspace.py` names a telemetry folder for other tools; core never writes it.)

## 💾 Written to disk

| File | By |
|---|---|
| `book.json`, `events.jsonl`, `.lock` | `BookStore`, in the folder you give it |
| `run.json`, `steps.jsonl`, `shots/`, screen trees | `Recorder`, in a run folder |
| a temporary folder with the system text | each plan call; removed after |
| a temporary PNG and JPEG | `imaging`, when it shrinks with macOS `sips`; removed after |

Plan calls run with `--no-session-persistence`, so Claude Code is asked not to save them.
