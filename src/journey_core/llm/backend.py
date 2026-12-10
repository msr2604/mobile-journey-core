"""Which way the model is called, picked the same way by every tool.

- "plan": the Claude Code command line, signed in with a Claude subscription. Nothing to
  set up beyond `claude` itself. This is the default.
- "api": the Anthropic API, with the key in ANTHROPIC_API_KEY. For teams, CI and any use a
  personal subscription does not cover. Needs `pip install "mobile-journey-core[api]"`.

A tool's `--backend` flag wins; without it the JOURNEY_BACKEND environment variable is
read; without that it is "plan".
"""

import os
from collections.abc import Mapping
from typing import Any

from journey_core.errors import ConfigError
from journey_core.llm.api import AnthropicAPILLM
from journey_core.llm.claude_code import ClaudeCodeLLM
from journey_core.llm.port import LLM

PLAN, API = "plan", "api"
BACKENDS = (PLAN, API)
BACKEND_ENV = "JOURNEY_BACKEND"


def backend_from(flag: str | None = None, env: Mapping[str, str] | None = None) -> str:
    """The backend to use: the flag, else JOURNEY_BACKEND, else "plan"."""
    env = os.environ if env is None else env
    chosen = (flag or env.get(BACKEND_ENV, "") or PLAN).strip().lower()
    if chosen not in BACKENDS:
        raise ConfigError(f"the backend must be one of {', '.join(BACKENDS)}, not {chosen!r}")
    return chosen


def make_llm(backend: str, model: str, effort: str, image_max_side: int = 0,
             runner: Any = None) -> LLM:
    """The model behind `backend`. `runner` is for the "plan" backend only (how the
    `claude` command is run, so a tool can stop its calls); the API backend has none.
    The API key is read from the environment by Anthropic's own library, never passed on
    a command line; without one, the first call says which variable to set."""
    if backend == API:
        return AnthropicAPILLM(model, effort, image_max_side=image_max_side)
    if backend != PLAN:
        raise ConfigError(f"the backend must be one of {', '.join(BACKENDS)}, not {backend!r}")
    more = {"runner": runner} if runner is not None else {}
    return ClaudeCodeLLM(model, effort, image_max_side=image_max_side, **more)
