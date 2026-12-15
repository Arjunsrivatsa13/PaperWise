from __future__ import annotations

import json
from typing import Any, AsyncIterator, Dict, List, Optional

import httpx

from app.config import Settings
from app.services.llm.base import (
    BaseLLMProvider,
    LLMConfigurationError,
    LLMMessage,
    LLMProviderError,
    LLMResponse,
)


class GeminiProvider(BaseLLMProvider):
    provider_name = "gemini"

    def __init__(self, api_key: str, timeout_seconds: int = 90) -> None:
        clean_key = (api_key or "").strip()
        if not clean_key or clean_key.lower().startswith(("your_", "<your", "changeme", "replace_")):
            raise LLMConfigurationError(
                "GEMINI_API_KEY is not configured. Set a valid GEMINI_API_KEY in .env or switch LLM_PROVIDER."
            )
        self.api_key = clean_key
        self.timeout_seconds = timeout_seconds
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"

    def _headers(self) -> Dict[str, str]:
        return {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }

    def _build_payload(
        self,
        messages: List[LLMMessage],
        temperature: float,
        max_tokens: int,
        json_mode: bool = False,
    ) -> Dict[str, Any]:
        system_parts = [m.content for m in messages if m.role == "system"]
        contents = []
        for m in messages:
            if m.role == "system":
                continue
            role = "model" if m.role == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": m.content}]})

        generation_config: Dict[str, Any] = {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        }
        if json_mode:
            generation_config["responseMimeType"] = "application/json"

        payload: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": generation_config,
        }
        if system_parts:
            payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}
        return payload

    async def generate(
        self,
        messages: List[LLMMessage],
        model: str,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        json_mode: bool = False,
        timeout_seconds: Optional[int] = None,
    ) -> LLMResponse:
        url = f"{self.base_url}/models/{model}:generateContent"
        payload = self._build_payload(messages, temperature, max_tokens, json_mode=json_mode)
        effective_timeout = timeout_seconds or self.timeout_seconds
        try:
            async with httpx.AsyncClient(timeout=effective_timeout) as client:
                resp = await client.post(url, headers=self._headers(), json=payload)
        except httpx.ConnectError:
            # Retry directly bypassing potentially stale HTTP_PROXY/HTTPS_PROXY environment variables
            async with httpx.AsyncClient(timeout=effective_timeout, trust_env=False) as client:
                resp = await client.post(url, headers=self._headers(), json=payload)
        if resp.status_code >= 400:
            err_msg = resp.text[:400]
            try:
                err_msg = resp.json().get("error", {}).get("message", err_msg)
            except Exception:
                pass
            if resp.status_code in (400, 401, 403, 404):
                raise LLMProviderError(
                    f"Gemini API rejected the request ({resp.status_code}): {err_msg}. "
                    "Verify GEMINI_API_KEY and LLM_MODEL in .env.",
                    retryable=False,
                )
            raise LLMProviderError(f"Gemini API error ({resp.status_code}): {err_msg}")
        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise LLMProviderError(f"Gemini returned no candidates: {data}")
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(part.get("text", "") for part in parts if not part.get("thought"))
        if not text.strip():
            finish_reason = candidates[0].get("finishReason", "UNKNOWN")
            raise LLMProviderError(f"Gemini returned an empty response (finishReason={finish_reason}).")
        return LLMResponse(
            content=text,
            model=model,
            provider=self.provider_name,
            usage=data.get("usageMetadata", {}),
        )

    async def stream(
        self,
        messages: List[LLMMessage],
        model: str,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        timeout_seconds: Optional[int] = None,
    ) -> AsyncIterator[str]:
        url = f"{self.base_url}/models/{model}:streamGenerateContent"
        payload = self._build_payload(messages, temperature, max_tokens, json_mode=False)
        effective_timeout = timeout_seconds or self.timeout_seconds
        try:
            client_ctx = httpx.AsyncClient(timeout=effective_timeout)
            async with client_ctx as client:
                async with client.stream(
                    "POST", url, headers=self._headers(), params={"alt": "sse"}, json=payload
                ) as resp:
                    if resp.status_code >= 400:
                        body = await resp.aread()
                        raw_err = body.decode("utf-8", errors="ignore")[:400]
                        retryable = resp.status_code not in (400, 401, 403, 404)
                        raise LLMProviderError(
                            f"Gemini stream error ({resp.status_code}): {raw_err}",
                            retryable=retryable,
                        )
                    async for line in resp.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        raw = line[5:].strip()
                        if not raw or raw == "[DONE]":
                            continue
                        try:
                            chunk = json.loads(raw)
                            for cand in chunk.get("candidates", []):
                                for part in cand.get("content", {}).get("parts", []):
                                    if part.get("thought"):
                                        continue
                                    t = part.get("text")
                                    if t:
                                        yield t
                        except json.JSONDecodeError:
                            continue
        except httpx.ConnectError:
            async with httpx.AsyncClient(timeout=effective_timeout, trust_env=False) as client:
                async with client.stream(
                    "POST", url, headers=self._headers(), params={"alt": "sse"}, json=payload
                ) as resp:
                    if resp.status_code >= 400:
                        body = await resp.aread()
                        raw_err = body.decode("utf-8", errors="ignore")[:400]
                        retryable = resp.status_code not in (400, 401, 403, 404)
                        raise LLMProviderError(
                            f"Gemini stream error ({resp.status_code}): {raw_err}",
                            retryable=retryable,
                        )
                    async for line in resp.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        raw = line[5:].strip()
                        if not raw or raw == "[DONE]":
                            continue
                        try:
                            chunk = json.loads(raw)
                            for cand in chunk.get("candidates", []):
                                for part in cand.get("content", {}).get("parts", []):
                                    if part.get("thought"):
                                        continue
                                    t = part.get("text")
                                    if t:
                                        yield t
                        except json.JSONDecodeError:
                            continue


class OpenAICompatibleProvider(BaseLLMProvider):
    """Supports OpenAI and Groq (OpenAI-compatible Chat Completions API)."""

    def __init__(
        self,
        provider_name: str,
        api_key: str,
        base_url: str,
        timeout_seconds: int = 90,
    ) -> None:
        if not api_key:
            env_name = f"{provider_name.upper()}_API_KEY"
            raise LLMConfigurationError(
                f"{env_name} is not configured. Set {env_name} in .env or switch LLM_PROVIDER."
            )
        self.provider_name = provider_name
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def generate(
        self,
        messages: List[LLMMessage],
        model: str,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        json_mode: bool = False,
        timeout_seconds: Optional[int] = None,
    ) -> LLMResponse:
        url = f"{self.base_url}/chat/completions"
        payload: Dict[str, Any] = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        async with httpx.AsyncClient(timeout=timeout_seconds or self.timeout_seconds) as client:
            resp = await client.post(url, headers=self._headers(), json=payload)
        if resp.status_code >= 400:
            raise LLMProviderError(f"{self.provider_name} API error ({resp.status_code}): {resp.text[:500]}")
        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            raise LLMProviderError(f"{self.provider_name} returned no choices: {data}")
        content = choices[0].get("message", {}).get("content", "")
        return LLMResponse(
            content=content or "",
            model=model,
            provider=self.provider_name,
            usage=data.get("usage", {}),
        )

    async def stream(
        self,
        messages: List[LLMMessage],
        model: str,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> AsyncIterator[str]:
        url = f"{self.base_url}/chat/completions"
        payload: Dict[str, Any] = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            async with client.stream("POST", url, headers=self._headers(), json=payload) as resp:
                if resp.status_code >= 400:
                    body = await resp.aread()
                    raise LLMProviderError(
                        f"{self.provider_name} stream error ({resp.status_code}): {body.decode('utf-8', errors='ignore')[:500]}"
                    )
                async for line in resp.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if not raw or raw == "[DONE]":
                        continue
                    try:
                        chunk = json.loads(raw)
                        for choice in chunk.get("choices", []):
                            delta = choice.get("delta", {}).get("content")
                            if delta:
                                yield delta
                    except json.JSONDecodeError:
                        continue


class OllamaProvider(BaseLLMProvider):
    provider_name = "ollama"

    def __init__(self, base_url: str = "http://localhost:11434", timeout_seconds: int = 120) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    async def generate(
        self,
        messages: List[LLMMessage],
        model: str,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        json_mode: bool = False,
        timeout_seconds: Optional[int] = None,
    ) -> LLMResponse:
        url = f"{self.base_url}/api/chat"
        payload: Dict[str, Any] = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }
        if json_mode:
            payload["format"] = "json"
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds or self.timeout_seconds) as client:
                resp = await client.post(url, json=payload)
        except httpx.HTTPError as exc:
            raise LLMProviderError(f"Failed to connect to Ollama at {self.base_url}: {exc}") from exc
        if resp.status_code >= 400:
            raise LLMProviderError(f"Ollama API error ({resp.status_code}): {resp.text[:500]}")
        data = resp.json()
        return LLMResponse(
            content=data.get("message", {}).get("content", ""),
            model=model,
            provider=self.provider_name,
            usage={"eval_count": data.get("eval_count", 0)},
        )

    async def stream(
        self,
        messages: List[LLMMessage],
        model: str,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> AsyncIterator[str]:
        url = f"{self.base_url}/api/chat"
        payload: Dict[str, Any] = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": True,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                async with client.stream("POST", url, json=payload) as resp:
                    if resp.status_code >= 400:
                        body = await resp.aread()
                        raise LLMProviderError(
                            f"Ollama stream error ({resp.status_code}): {body.decode('utf-8', errors='ignore')[:500]}"
                        )
                    async for line in resp.aiter_lines():
                        if not line.strip():
                            continue
                        try:
                            chunk = json.loads(line)
                            text = chunk.get("message", {}).get("content")
                            if text:
                                yield text
                        except json.JSONDecodeError:
                            continue
        except httpx.HTTPError as exc:
            raise LLMProviderError(f"Ollama streaming failed: {exc}") from exc


def create_provider(settings: Settings) -> BaseLLMProvider:
    provider = settings.LLM_PROVIDER.lower().strip()
    if provider == "gemini":
        return GeminiProvider(
            settings.effective_gemini_api_key,
            timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
        )
    if provider == "openai":
        return OpenAICompatibleProvider(
            "openai",
            settings.OPENAI_API_KEY,
            settings.OPENAI_BASE_URL,
            timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
        )
    if provider == "groq":
        return OpenAICompatibleProvider(
            "groq",
            settings.GROQ_API_KEY,
            settings.GROQ_BASE_URL,
            timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
        )
    if provider == "ollama":
        return OllamaProvider(settings.OLLAMA_BASE_URL, timeout_seconds=settings.LLM_TIMEOUT_SECONDS)
    raise LLMConfigurationError(
        f"Unsupported LLM_PROVIDER '{settings.LLM_PROVIDER}'. Choose one of: gemini, openai, groq, ollama."
    )
