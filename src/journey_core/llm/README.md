# llm

The model, behind a small interface: one request, one answer that matches a JSON schema.

| Item | What |
|---|---|
| **Takes in** | a `Request`: instructions, a prompt, a JSON schema, and optionally screenshots |
| **Gives back** | a `Reply`: the answer as data, with tokens, time and cost |
| **Depends on** | `errors.py`, `imaging.py` |

## Use it alone

```python
from journey_core.llm import ClaudeCodeLLM, Request, ask_with_retry

llm = ClaudeCodeLLM("claude-opus-5-5", "medium")
reply = ask_with_retry(llm, Request(
    system="You name colours.",
    prompt="What colour is a ripe banana?",
    schema={"type": "object", "required": ["colour"], "additionalProperties": False,
            "properties": {"colour": {"type": "string"}}}))
print(reply.data["colour"], reply.cost_usd)
```

## Two ways to reach Claude

| Backend | `ClaudeCodeLLM` (default) | `AnthropicAPILLM` (opt-in) |
|---|---|---|
| Uses | Claude Code on a Claude plan | the Anthropic API, billed per call |
| Turn on | nothing | `--backend api` on a tool (or `JOURNEY_BACKEND=api`), with `ANTHROPIC_API_KEY` set and `pip install "mobile-journey-core[api]"` |

On both backends a move of the agent gets no tools at all, and only research may search
the web, never on a blocked site. On the plan backend each call is also boxed in: none of
your Claude Code settings or memory are loaded and the environment is scrubbed of keys.
The API backend is used only when you ask for it; it is new and tested against a
stand-in for the API, not yet in daily use.

## Inside

`port.py` the interface · `claude_code.py` · `api.py` the two adapters ·
`search_guard.py` the hook that keeps blocked sites out of a plan call's web search
