"""Thin wrapper around ONE OpenAI-compatible chat endpoint (Gemini by default).

Gemini, Groq, OpenAI and a local Ollama server all expose the same chat-completions API, so the
provider is just three settings: LLM_BASE_URL, LLM_MODEL, LLM_API_KEY. Every response is parsed
into a Pydantic model; anything that fails validation becomes an LLMError, never a silent guess.
"""
from __future__ import annotations

import json
import os
import re
import time

from pydantic import BaseModel, ValidationError

from .config import Settings

# Transient provider failures (HTTP 500, timeouts, dropped connections) are retried with a short wait.
# Waits before the 2nd and 3rd attempt. Rate-limit/quota (429), bad key, unknown model and bad
# request are NOT retried: retrying them only wastes quota or repeats the same failure.
RETRY_WAITS_S = (2.0, 4.0)


class LLMError(RuntimeError):
    pass


def _extract_json(text: str) -> str:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S)
    if fence:
        return fence.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise LLMError("model did not return a JSON object")
    return text[start : end + 1]


class LLMClient:
    def __init__(self, settings: Settings):
        if not settings.llm_configured:
            raise LLMError("No LLM API key configured (set LLM_API_KEY or GEMINI_API_KEY in .env)")
        from openai import OpenAI

        self.settings = settings
        self.model = settings.llm_model
        self.client = OpenAI(
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url or None,
            timeout=settings.llm_timeout_s,
            # Retries are handled by complete_json (RETRY_WAITS_S). The SDK's own retry would multiply
            # the attempts and make timings unpredictable.
            max_retries=0,
        )
        self.last_latency_ms = 0.0

    def _base_kwargs(self, with_effort: bool) -> dict:
        kw: dict = {"model": self.model}
        temp = os.environ.get("LLM_TEMPERATURE", "").strip()
        if temp:
            kw["temperature"] = float(temp)
        if with_effort and self.settings.llm_reasoning_effort:
            kw["reasoning_effort"] = self.settings.llm_reasoning_effort
        return kw

    def _complete_once(self, messages: list[dict], schema: type[BaseModel]) -> BaseModel:
        import openai

        try:
            # Preferred path: provider-enforced JSON schema (structured output).
            r = self.client.chat.completions.parse(
                messages=messages, response_format=schema, **self._base_kwargs(True)
            )
            parsed = r.choices[0].message.parsed
            if parsed is None:
                raise LLMError("structured output was empty or refused")
            return parsed
        except openai.BadRequestError:
            # Provider rejected the schema or a parameter: retry with a JSON instruction,
            # still validated by Pydantic below.
            schema_hint = json.dumps(schema.model_json_schema())
            msgs = messages + [
                {"role": "user", "content": f"Respond with ONLY a JSON object matching this JSON schema: {schema_hint}"}
            ]
            r = self.client.chat.completions.create(messages=msgs, **self._base_kwargs(False))
            content = r.choices[0].message.content or ""
            return schema.model_validate_json(_extract_json(content))

    def _complete_with_retries(self, messages: list[dict], schema: type[BaseModel]) -> BaseModel:
        import openai

        transient = (openai.InternalServerError, openai.APITimeoutError, openai.APIConnectionError)
        for attempt in range(len(RETRY_WAITS_S) + 1):
            try:
                return self._complete_once(messages, schema)
            except transient:
                if attempt == len(RETRY_WAITS_S):
                    raise  # out of attempts: the caller reports the last error
                time.sleep(RETRY_WAITS_S[attempt])
        raise AssertionError("unreachable")  # the loop always returns or raises

    def complete_json(self, system: str, user: str, schema: type[BaseModel]) -> BaseModel:
        import openai

        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        t0 = time.perf_counter()
        try:
            return self._complete_with_retries(messages, schema)
        except LLMError:
            raise
        except ValidationError as e:
            raise LLMError(f"invalid structured output: {e.errors()[0]['msg']}") from e
        except openai.AuthenticationError as e:
            raise LLMError("authentication failed - check LLM_API_KEY") from e
        except openai.NotFoundError as e:
            raise LLMError(f"model '{self.model}' not found at the provider - check LLM_MODEL") from e
        except openai.RateLimitError as e:
            raise LLMError("provider rate limit / quota exceeded") from e
        except (openai.APITimeoutError, openai.APIConnectionError) as e:
            raise LLMError(f"provider unreachable: {type(e).__name__}") from e
        except openai.APIError as e:
            raise LLMError(f"provider error: {type(e).__name__}") from e
        except Exception as e:  # anything unexpected is still reported as an LLM failure
            raise LLMError(f"unexpected LLM client error: {type(e).__name__}") from e
        finally:
            self.last_latency_ms = round((time.perf_counter() - t0) * 1000, 1)
