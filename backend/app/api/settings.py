from __future__ import annotations

import time
from fastapi import APIRouter, Depends, HTTPException, status

from app.config import get_settings
from app.core.security import get_current_user
from app.models.models import User
from app.services.llm.base import LLMConfigurationError, LLMMessage, LLMProviderError
from app.services.llm.engine import get_llm_engine

router = APIRouter(prefix="/api/settings", tags=["Settings"])


@router.get("/llm-status")
def get_llm_status(current_user: User = Depends(get_current_user)):
    settings = get_settings()
    status_info = get_llm_engine().provider_status()
    return {
        **status_info,
        "supported_providers": ["gemini", "openai", "groq", "ollama"],
        "temperature": settings.LLM_TEMPERATURE,
        "max_tokens": settings.LLM_MAX_TOKENS,
        "chunk_size_tokens": settings.CHUNK_SIZE_TOKENS,
        "chunk_overlap_tokens": settings.CHUNK_OVERLAP_TOKENS,
        "rag_top_k": settings.RAG_TOP_K,
        "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_MB,
    }


@router.post("/test-llm")
async def test_llm_connection(current_user: User = Depends(get_current_user)):
    engine = get_llm_engine()
    started = time.perf_counter()
    try:
        resp = await engine.generate_text(
            messages=[
                LLMMessage(role="system", content="Reply with one short sentence confirming readiness."),
                LLMMessage(role="user", content="Confirm PAPERWISE LLM connectivity."),
            ],
            temperature=0.0,
            max_tokens=512,
        )
        latency_ms = round((time.perf_counter() - started) * 1000)
        return {
            "ok": True,
            "provider": resp.provider,
            "model": resp.model,
            "latency_ms": latency_ms,
            "sample_reply": resp.content.strip()[:180],
        }
    except LLMConfigurationError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except LLMProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))
