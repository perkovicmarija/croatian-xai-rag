"""RAGAS (ragas 0.4.4) on top of the shared Azure client, so every call is cached and logged.

RAGAS metrics call `llm.agenerate(prompt, ResponseModel)` with a self-contained English prompt
that already asks for JSON in the model's schema. This adapter sends that prompt unchanged as
one user message through `croer.azure.AzureChat` and validates the reply against the model.
Each parsed output is appended to `trace`, so a script can keep the statements and verdicts
behind a score. Needs the ragas venv (`docs/supek.md`); the module itself imports ragas only
when `RagasAzureLLM` is built.
"""

from __future__ import annotations

import asyncio
import json
import re

JSON_BLOCK = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def parse_json_reply(text: str) -> dict:
    """The JSON object in a reply: plain, inside a ``` block, or the outermost {...}."""
    text = (text or "").strip()
    m = JSON_BLOCK.search(text)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        i, j = text.find("{"), text.rfind("}")
        if i < 0 or j <= i:
            raise
        return json.loads(text[i:j + 1])


class BudgetSpent(RuntimeError):
    pass


def make_llm(chat, params: dict, trace: list | None = None, tries: int = 3,
             budget: dict | None = None):
    """A ragas InstructorBaseRagasLLM backed by `chat` (an AzureChat).

    A reply that does not parse or validate is asked again with the next `repeat` index (part
    of the cache key only), at most `tries` times; then the error is raised. `budget`
    ({"limit": usd, "spent": usd}, shared between items): once spent, only cached replies are
    used and a missing one raises BudgetSpent.
    """
    from ragas.llms.base import InstructorBaseRagasLLM

    from croer.azure import message_text

    class RagasAzureLLM(InstructorBaseRagasLLM):
        def __init__(self):
            self.chat, self.params, self.trace = chat, dict(params), trace

        def generate(self, prompt, response_model):
            err = None
            for rep in range(tries):
                msgs = [{"role": "user", "content": prompt}]
                over = budget is not None and budget["spent"] >= budget["limit"]
                rec = self.chat.complete(msgs, repeat=rep or None, cache_only=over,
                                         **self.params)
                if rec is None:
                    raise BudgetSpent(f"budget {budget['limit']} USD spent")
                if budget is not None and not rec.get("cached"):
                    budget["spent"] += (rec.get("usage") or {}).get("cost_usd") or 0.0
                try:
                    out = response_model.model_validate(parse_json_reply(message_text(rec)))
                except Exception as e:  # noqa: BLE001 - JSON or validation error: ask again
                    err = e
                    continue
                if self.trace is not None:
                    self.trace.append({"output": response_model.__name__,
                                       "value": out.model_dump(), "repeat": rep})
                return out
            raise ValueError(f"no valid {response_model.__name__} after {tries} tries: {err}")

        async def agenerate(self, prompt, response_model):
            return await asyncio.to_thread(self.generate, prompt, response_model)

    return RagasAzureLLM()
