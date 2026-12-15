from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Dict, List, Optional


class LLMConfigurationError(RuntimeError):
    """Raised when the configured LLM provider lacks credentials or valid config."""


class LLMProviderError(RuntimeError):
    """Raised when an LLM API call fails."""

    def __init__(self, message: str, retryable: bool = True) -> None:
        super().__init__(message)
        self.retryable = retryable


@dataclass
class LLMMessage:
    role: str  # "system" | "user" | "assistant"
    content: str


@dataclass
class LLMResponse:
    content: str
    model: str
    provider: str
    usage: Dict[str, Any] = field(default_factory=dict)


class TokenBudgeter:
    """Lightweight, deterministic token estimator and context window manager."""

    @staticmethod
    def estimate_tokens(text: str) -> int:
        if not text:
            return 0
        # ~4 characters per token on average for English academic prose
        return max(1, (len(text) + 3) // 4)

    @classmethod
    def truncate_to_tokens(cls, text: str, max_tokens: int) -> str:
        if max_tokens <= 0:
            return ""
        max_chars = max_tokens * 4
        if len(text) <= max_chars:
            return text
        return text[:max_chars] + "\n...[truncated to fit context token budget]"

    @classmethod
    def fit_items_to_budget(
        cls,
        items: List[Dict[str, Any]],
        text_key: str,
        max_tokens: int,
    ) -> List[Dict[str, Any]]:
        selected: List[Dict[str, Any]] = []
        used = 0
        for item in items:
            t = cls.estimate_tokens(str(item.get(text_key, "")))
            if used + t > max_tokens:
                if not selected and max_tokens > 100:
                    copy_item = dict(item)
                    copy_item[text_key] = cls.truncate_to_tokens(str(item.get(text_key, "")), max_tokens)
                    selected.append(copy_item)
                break
            selected.append(item)
            used += t
        return selected


class BaseLLMProvider(ABC):
    provider_name: str = "base"

    @abstractmethod
    async def generate(
        self,
        messages: List[LLMMessage],
        model: str,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        json_mode: bool = False,
        timeout_seconds: Optional[int] = None,
    ) -> LLMResponse:
        raise NotImplementedError

    @abstractmethod
    async def stream(
        self,
        messages: List[LLMMessage],
        model: str,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> AsyncIterator[str]:
        raise NotImplementedError
