"""Model access: a small interface (`LLM`) and two adapters behind it: Claude Code on a
Claude plan (the default), and the Anthropic API (opt-in, billed per call).

`make_llm(backend_from(flag), model, effort)` picks between them the same way in every
tool (journey_core.llm.backend).

Depends on: journey_core.errors and journey_core.imaging.
"""

from journey_core.errors import LLMError
from journey_core.llm.api import AnthropicAPILLM
from journey_core.llm.backend import BACKENDS, backend_from, make_llm
from journey_core.llm.claude_code import ClaudeCodeLLM
from journey_core.llm.port import LLM, Reply, Request, ask_with_retry

__all__ = ["BACKENDS", "LLM", "AnthropicAPILLM", "ClaudeCodeLLM", "LLMError", "Reply",
           "Request", "ask_with_retry", "backend_from", "make_llm"]
