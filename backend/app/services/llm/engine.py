from __future__ import annotations

import asyncio
import json
import re
from typing import AsyncIterator, List, Optional, Type, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import Settings, get_settings
from app.core.logging import logger
from app.services.llm.base import (
    BaseLLMProvider,
    LLMConfigurationError,
    LLMMessage,
    LLMProviderError,
    LLMResponse,
)
from app.services.llm.providers import create_provider

T = TypeVar("T", bound=BaseModel)


def _extract_json_object(raw_text: str) -> str:
    text = raw_text.strip()
    # Strip markdown code fences if present
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if fence_match:
        text = fence_match.group(1).strip()

    # Locate outermost JSON object or array
    start_obj = text.find("{")
    start_arr = text.find("[")
    if start_obj == -1 and start_arr == -1:
        return text
    if start_arr != -1 and (start_obj == -1 or start_arr < start_obj):
        end_arr = text.rfind("]")
        return text[start_arr : end_arr + 1] if end_arr != -1 else text[start_arr:]
    end_obj = text.rfind("}")
    return text[start_obj : end_obj + 1] if end_obj != -1 else text[start_obj:]


def _validate_structured_json(raw_json: str, schema: Type[T]) -> T:
    """Validate JSON string against Pydantic schema, unwrapping single-item list wrappers if emitted."""
    data = json.loads(raw_json)
    if isinstance(data, list) and len(data) == 1 and isinstance(data[0], dict):
        data = data[0]
    return schema.model_validate(data)


def _describe_transport_exc(exc: Exception) -> str:
    msg = str(exc).strip()
    return f"{type(exc).__name__}: {msg}" if msg else f"{type(exc).__name__} (connection or read timed out)"


class LLMIntelligenceEngine:
    """
    Central provider-independent LLM orchestrator with retries,
    Pydantic schema validation, streaming, and error handling.
    """

    def __init__(
        self,
        settings: Optional[Settings] = None,
        provider: Optional[BaseLLMProvider] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._override_provider = provider

    def _get_provider(self) -> BaseLLMProvider:
        if self._override_provider is not None:
            return self._override_provider
        return create_provider(self.settings)

    def provider_status(self) -> dict:
        provider = self.settings.LLM_PROVIDER.lower().strip()
        configured = False
        if provider == "gemini":
            gkey = self.settings.effective_gemini_api_key
            configured = bool(gkey) and not gkey.lower().startswith(("your_", "<your", "changeme", "replace_"))
        elif provider == "openai":
            configured = bool(self.settings.OPENAI_API_KEY.strip())
        elif provider == "groq":
            configured = bool(self.settings.GROQ_API_KEY.strip())
        elif provider == "ollama":
            configured = True
        return {
            "provider": provider,
            "model": self.settings.LLM_MODEL,
            "configured": configured,
            "embedding_provider": self.settings.EMBEDDING_PROVIDER,
            "embedding_model": self.settings.EMBEDDING_MODEL,
        }

    async def generate_text(
        self,
        messages: List[LLMMessage],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
    ) -> LLMResponse:
        provider = self._get_provider()
        temp = self.settings.LLM_TEMPERATURE if temperature is None else temperature
        tokens = self.settings.LLM_MAX_TOKENS if max_tokens is None else max_tokens
        retries = max(1, self.settings.LLM_MAX_RETRIES)

        models_to_try = [self.settings.LLM_MODEL]
        if self._override_provider is None:
            models_to_try.extend(self.settings.fallback_model_list)

        last_err: Optional[Exception] = None
        for m_idx, model_name in enumerate(models_to_try):
            has_fallbacks = m_idx < len(models_to_try) - 1
            model_retries = 1 if (m_idx == 0 and has_fallbacks) else retries
            per_call_timeout = 12 if (m_idx == 0 and has_fallbacks) else self.settings.LLM_TIMEOUT_SECONDS
            for attempt in range(1, model_retries + 1):
                try:
                    kwargs = {
                        "messages": messages,
                        "model": model_name,
                        "temperature": temp,
                        "max_tokens": tokens,
                        "json_mode": json_mode,
                    }
                    if self._override_provider is None:
                        kwargs["timeout_seconds"] = per_call_timeout
                    return await provider.generate(**kwargs)
                except LLMConfigurationError:
                    raise
                except LLMProviderError as exc:
                    last_err = exc
                    logger.warning(
                        "LLM generate attempt %d/%d failed (%s:%s): %s",
                        attempt,
                        model_retries,
                        provider.provider_name,
                        model_name,
                        exc,
                    )
                    if not exc.retryable:
                        # On 404 model-not-found, allow fallback to next configured model
                        if "(404)" in str(exc) and m_idx < len(models_to_try) - 1:
                            break
                        raise
                    if attempt < model_retries:
                        await asyncio.sleep(min(2 ** (attempt - 1), 4))
                except (httpx.HTTPError, asyncio.TimeoutError) as exc:
                    err_detail = _describe_transport_exc(exc)
                    last_err = LLMProviderError(err_detail)
                    logger.warning(
                        "LLM generate attempt %d/%d transport error (%s:%s): %s",
                        attempt,
                        model_retries,
                        provider.provider_name,
                        model_name,
                        err_detail,
                    )
                    if attempt < model_retries:
                        await asyncio.sleep(min(2 ** (attempt - 1), 4))

        raise LLMProviderError(f"LLM generation failed across {models_to_try}: {last_err}")

    async def generate_structured(
        self,
        messages: List[LLMMessage],
        schema: Type[T],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> tuple[T, str]:
        """Generate JSON from the LLM and validate strictly against a Pydantic schema."""
        schema_json = json.dumps(schema.model_json_schema(), indent=2)
        augmented_messages = list(messages)
        augmented_messages[-1] = LLMMessage(
            role=augmented_messages[-1].role,
            content=(
                f"{augmented_messages[-1].content}\n\n"
                f"Respond ONLY with valid JSON conforming to this Pydantic JSON Schema:\n{schema_json}"
            ),
        )

        resp = await self.generate_text(
            augmented_messages,
            temperature=temperature if temperature is not None else 0.15,
            max_tokens=max_tokens,
            json_mode=True,
        )

        raw_json = _extract_json_object(resp.content)
        try:
            parsed = _validate_structured_json(raw_json, schema)
            return parsed, f"{resp.provider}:{resp.model}"
        except (ValidationError, json.JSONDecodeError) as first_err:
            logger.warning("Structured output validation failed; attempting repair pass: %s", first_err)
            repair_messages = [
                LLMMessage(
                    role="system",
                    content=(
                        "You repair malformed JSON so that it strictly conforms to the target Pydantic JSON Schema. "
                        "Preserve all original facts and return ONLY valid JSON."
                    ),
                ),
                LLMMessage(
                    role="user",
                    content=(
                        f"Validation error:\n{first_err}\n\n"
                        f"Target schema:\n{schema_json}\n\n"
                        f"Invalid output:\n{resp.content}"
                    ),
                ),
            ]
            repair_resp = await self.generate_text(
                repair_messages,
                temperature=0.0,
                max_tokens=max_tokens,
                json_mode=True,
            )
            repaired_json = _extract_json_object(repair_resp.content)
            try:
                parsed = _validate_structured_json(repaired_json, schema)
                return parsed, f"{repair_resp.provider}:{repair_resp.model}"
            except (ValidationError, json.JSONDecodeError) as second_err:
                raise LLMProviderError(
                    f"LLM returned invalid structured JSON even after repair: {second_err}"
                ) from second_err

    async def stream_text(
        self,
        messages: List[LLMMessage],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> AsyncIterator[str]:
        provider = self._get_provider()
        temp = self.settings.LLM_TEMPERATURE if temperature is None else temperature
        tokens = self.settings.LLM_MAX_TOKENS if max_tokens is None else max_tokens

        models_to_try = [self.settings.LLM_MODEL]
        if self._override_provider is None:
            models_to_try.extend(self.settings.fallback_model_list)

        last_err: Optional[Exception] = None
        for m_idx, model_name in enumerate(models_to_try):
            emitted_any = False
            has_fallbacks = m_idx < len(models_to_try) - 1
            try:
                stream_kwargs = {
                    "messages": messages,
                    "model": model_name,
                    "temperature": temp,
                    "max_tokens": tokens,
                }
                if self._override_provider is None and isinstance(provider, object) and provider.provider_name == "gemini" and has_fallbacks:
                    stream_kwargs["timeout_seconds"] = 12
                async for chunk in provider.stream(**stream_kwargs):
                    emitted_any = True
                    yield chunk
                return
            except LLMProviderError as exc:
                last_err = exc
                logger.warning("LLM stream failed on %s:%s: %s", provider.provider_name, model_name, exc)
                if emitted_any or (not exc.retryable and "(404)" not in str(exc)):
                    raise
                if m_idx == len(models_to_try) - 1:
                    raise
            except (httpx.HTTPError, asyncio.TimeoutError) as exc:
                err_detail = _describe_transport_exc(exc)
                last_err = LLMProviderError(err_detail)
                logger.warning("LLM stream transport error on %s:%s: %s", provider.provider_name, model_name, err_detail)
                if emitted_any or m_idx == len(models_to_try) - 1:
                    raise LLMProviderError(f"LLM streaming failed: {err_detail}") from exc

        if last_err:
            raise LLMProviderError(f"LLM streaming failed: {last_err}")


def get_llm_engine() -> LLMIntelligenceEngine:
    return LLMIntelligenceEngine(get_settings())
