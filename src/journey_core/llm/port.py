"""What journey needs from a model, and nothing about how it is reached.

Research and exploration depend on this small interface only, so tests script the answers
and another provider can be added without touching them.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from journey_core.errors import LLMError, PlanLimitError


@dataclass(frozen=True, slots=True)
class Request:
    system: str
    prompt: str
    schema: dict[str, Any]                  # JSON schema the answer must match
    images: tuple[bytes, ...] = ()          # PNG screenshots to look at
    web: bool = False                       # may search and read the public web
    blocked_domains: tuple[str, ...] = ()   # never fetched (with web=True)
    # The part of the prompt that rarely changes between calls (the journey list). It is
    # sent first, before the screenshots, so repeated calls read it from the cache.
    prefix: str = ""


@dataclass(frozen=True, slots=True)
class Reply:
    data: dict[str, Any]
    model: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    seconds: float = 0.0
    cost_usd: float = 0.0                   # at API list prices, as the model's tool reports it


class LLM(Protocol):
    def ask(self, request: Request) -> Reply:
        """One structured answer. Raises LLMError (or PlanLimitError) when there is none."""
        ...


RETRY_WAIT_S = 2.0          # a real model's wait before the second try; doubled after


def ask_with_retry(llm: LLM, request: Request, tries: int = 2, wait: float | None = None,
                   sleep: Callable[[float], None] = time.sleep) -> Reply:
    """Ask again after a failed call or an unusable answer, waiting a little longer each
    time (2 s, 4 s, 8 s...) so a busy service gets a moment. A plan limit is never retried.

    The first wait is `wait`, or else the model's own `retry_wait` (the real adapters say
    RETRY_WAIT_S; a fake in a test says nothing, so tests never sleep)."""
    if wait is None:
        wait = float(getattr(llm, "retry_wait", 0.0))
    last: LLMError | None = None
    for attempt in range(max(1, tries)):
        if attempt and wait > 0:
            sleep(wait * 2 ** (attempt - 1))
        try:
            return llm.ask(request)
        except PlanLimitError:
            raise
        except LLMError as err:
            last = err
    assert last is not None  # noqa: S101 - the loop ran at least once
    raise last
