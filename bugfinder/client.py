"""Thin wrapper around the Anthropic SDK.

Centralizes model config so the rest of the codebase never hardcodes a model id
or the refusal-fallback plumbing. Fable 5's safety classifiers can decline a
request (HTTP 200 with stop_reason == "refusal"); we opt into a server-side
fallback to Opus 4.8 by default so a false-positive decline on benign code work
doesn't silently abort a run.

Also accumulates token usage per run (see `Usage`), so the harness can report
cost-per-fix and the effort sweep can plot success rate vs. spend.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import anthropic

MODEL = "claude-fable-5"
FALLBACK_MODEL = "claude-opus-4-8"
_FALLBACK_BETA = "server-side-fallback-2026-06-01"

# $/1M tokens for the primary model (Fable 5). Fallback-served tokens are a
# small minority; we price everything at the primary rate for simplicity.
PRICE_IN_PER_MTOK = 10.00
PRICE_OUT_PER_MTOK = 50.00

_client = anthropic.Anthropic()


@dataclass
class Usage:
    """Accumulates token usage across the calls of one agent run."""
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    calls: int = 0

    def add(self, u) -> None:
        self.calls += 1
        self.input_tokens += u.input_tokens or 0
        self.output_tokens += u.output_tokens or 0
        self.cache_read_tokens += getattr(u, "cache_read_input_tokens", 0) or 0

    @property
    def cost_usd(self) -> float:
        # cache reads bill at ~0.1x input price
        full = self.input_tokens * PRICE_IN_PER_MTOK
        cached = self.cache_read_tokens * PRICE_IN_PER_MTOK * 0.1
        out = self.output_tokens * PRICE_OUT_PER_MTOK
        return (full + cached + out) / 1_000_000

    def as_dict(self) -> dict:
        return {
            "calls": self.calls,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cache_read_tokens": self.cache_read_tokens,
            "cost_usd": round(self.cost_usd, 4),
        }


def create_message(*, system, messages, tools=None, max_tokens=16000,
                   effort="high", usage: Usage | None = None):
    """One place that talks to the API. Returns a Message.

    Thinking is always on for Fable 5 — we don't pass a `thinking` param.
    Depth is controlled with output_config.effort instead.
    """
    kwargs = dict(
        model=MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=messages,
        output_config={"effort": effort},
        betas=[_FALLBACK_BETA],
        fallbacks=[{"model": FALLBACK_MODEL}],
    )
    if tools:
        kwargs["tools"] = tools

    try:
        msg = _client.beta.messages.create(**kwargs)
    except (TypeError, anthropic.BadRequestError):
        # Older SDK or an endpoint that doesn't accept the fallback params:
        # retry on the stable endpoint without them so the scaffold still runs.
        kwargs.pop("betas", None)
        kwargs.pop("fallbacks", None)
        msg = _client.messages.create(**kwargs)

    if usage is not None:
        usage.add(msg.usage)
    return msg


def text_of(message) -> str:
    """Concatenate the text blocks of a response, ignoring tool_use blocks."""
    return "".join(b.text for b in message.content if b.type == "text")
