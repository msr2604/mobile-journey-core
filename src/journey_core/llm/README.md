# llm

The model, behind a small interface: one request, one answer that matches a JSON schema.

| Item | What |
|---|---|
| **Takes in** | a `Request`: instructions, a prompt, a JSON schema, maybe screenshots or web access |
| **Gives back** | a `Reply`: the answer as a dict, with tokens, seconds and cost |
| **Depends on** | `errors.py`, `imaging.py` |

## Use it alone

```python
from journey_core.llm import ClaudeCodeLLM, Request, ask_with_retry

llm = ClaudeCodeLLM("claude-opus-5-5", "medium")      # your Claude Code login
reply = ask_with_retry(llm, Request(
    system="You name colours.",
    prompt="What colour is a ripe banana?",
    schema={"type": "object", "required": ["colour"], "additionalProperties": False,
            "properties": {"colour": {"type": "string"}}}))
print(reply.data["colour"], reply.cost_usd)
```

In tests, use `journey_core.testing.FakeLLM` instead. It needs no model.

## Two backends

`ClaudeCodeLLM` (default) runs `claude -p` on your Claude plan. `AnthropicAPILLM` calls the
API, billed per call; it is not yet tried against the real API. See
[docs/model-backends.md](../../../docs/model-backends.md).

## Inside

`port.py` the interface · `claude_code.py`, `api.py` the two backends · `backend.py`
picks one · `search_guard.py` the hook that keeps blocked sites out of research ·
`images.py` screenshots for the model
