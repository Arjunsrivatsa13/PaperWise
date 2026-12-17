from __future__ import annotations

import hashlib
import math
import os
import random
import re
import time
from functools import lru_cache

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
from typing import Any, Dict, List, Optional

import chromadb
import httpx

from app.config import Settings, get_settings
from app.core.logging import logger
from app.services.llm.base import LLMConfigurationError


class BaseEmbedder:
    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        raise NotImplementedError


class SentenceTransformerEmbedder(BaseEmbedder):
    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        self.model_name = model_name
        self._model = None

    def _load_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            logger.info("Loading SentenceTransformer embedding model: %s", self.model_name)
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        model = self._load_model()
        vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return [vec.tolist() for vec in vectors]


class DeterministicTestEmbedder(BaseEmbedder):
    """Fast deterministic n-gram hashing embedder used only in unit tests / offline isolation."""

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        results: List[List[float]] = []
        for text in texts:
            vec = [0.0] * self.dim
            tokens = re.findall(r"[a-z0-9]+", text.lower())
            for tok in tokens:
                digest = hashlib.sha256(tok.encode("utf-8")).digest()
                idx = int.from_bytes(digest[:4], "little") % self.dim
                sign = 1.0 if digest[4] % 2 == 0 else -1.0
                vec[idx] += sign
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            results.append([v / norm for v in vec])
        return results


class OpenAIEmbedder(BaseEmbedder):
    def __init__(self, api_key: str, base_url: str, model: str = "text-embedding-3-small") -> None:
        if not api_key:
            raise LLMConfigurationError("OPENAI_API_KEY required for OpenAI embeddings.")
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        with httpx.Client(timeout=60) as client:
            resp = client.post(
                f"{self.base_url}/embeddings",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"input": texts, "model": self.model},
            )
        resp.raise_for_status()
        data = resp.json()["data"]
        return [item["embedding"] for item in sorted(data, key=lambda x: x["index"])]


class GeminiEmbedder(BaseEmbedder):
    _BATCH_SIZE = 50
    _MAX_RETRIES = 4
    _RETRYABLE_STATUS = {429, 500, 502, 503, 504}

    def __init__(self, api_key: str, model: str = "gemini-embedding-001") -> None:
        if not api_key:
            raise LLMConfigurationError("GEMINI_API_KEY required for Gemini embeddings.")
        self.api_key = api_key
        self.model = model

    def _post_with_retry(self, client: httpx.Client, url: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        last_exc: Optional[Exception] = None
        for attempt in range(self._MAX_RETRIES):
            try:
                resp = client.post(url, params={"key": self.api_key}, json=payload)
                if resp.status_code in self._RETRYABLE_STATUS:
                    wait_s = min(16.0, (1.5 ** attempt) + random.uniform(0.1, 0.6))
                    logger.warning(
                        "Gemini embedding returned HTTP %s (attempt %d/%d); retrying in %.2fs",
                        resp.status_code,
                        attempt + 1,
                        self._MAX_RETRIES,
                        wait_s,
                    )
                    time.sleep(wait_s)
                    continue
                resp.raise_for_status()
                return resp.json()
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                last_exc = exc
                wait_s = min(16.0, (1.5 ** attempt) + random.uniform(0.1, 0.6))
                logger.warning(
                    "Gemini embedding network/timeout error (%s, attempt %d/%d); retrying in %.2fs",
                    type(exc).__name__,
                    attempt + 1,
                    self._MAX_RETRIES,
                    wait_s,
                )
                time.sleep(wait_s)
        if last_exc:
            raise last_exc
        raise RuntimeError(f"Gemini embedding request failed after {self._MAX_RETRIES} attempts.")

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        vectors: List[List[float]] = []
        batch_url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:batchEmbedContents"
        with httpx.Client(timeout=60) as client:
            for start in range(0, len(texts), self._BATCH_SIZE):
                batch = texts[start : start + self._BATCH_SIZE]
                payload = {
                    "requests": [
                        {
                            "model": f"models/{self.model}",
                            "content": {"parts": [{"text": text}]},
                        }
                        for text in batch
                    ]
                }
                data = self._post_with_retry(client, batch_url, payload)
                batch_embeddings = data.get("embeddings") or []
                if len(batch_embeddings) != len(batch):
                    raise RuntimeError(
                        f"Gemini batchEmbedContents returned {len(batch_embeddings)} vectors for {len(batch)} texts."
                    )
                for item in batch_embeddings:
                    vectors.append(item["values"])
        return vectors


@lru_cache
def get_embedder(provider: str, model_name: str) -> BaseEmbedder:
    settings = get_settings()
    prov = provider.lower().strip()
    if prov == "sentence_transformers":
        return SentenceTransformerEmbedder(model_name)
    if prov == "openai":
        return OpenAIEmbedder(settings.OPENAI_API_KEY, settings.OPENAI_BASE_URL, model_name)
    if prov == "gemini":
        return GeminiEmbedder(settings.effective_gemini_api_key, model_name)
    if prov == "deterministic_test":
        return DeterministicTestEmbedder()
    return SentenceTransformerEmbedder(model_name)


class VectorStoreService:
    """ChromaDB persistent vector store enforcing strict user & workspace isolation."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        embedder: Optional[BaseEmbedder] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.settings.ensure_directories()
        self._client = chromadb.PersistentClient(path=self.settings.CHROMA_DIR)
        collection_name = "paperwise_chunks"
        if embedder is None and self.settings.EMBEDDING_PROVIDER.lower().strip() == "gemini":
            collection_name = "paperwise_chunks_gemini"
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        self._embedder = embedder

    @property
    def embedder(self) -> BaseEmbedder:
        if self._embedder is not None:
            return self._embedder
        return get_embedder(self.settings.EMBEDDING_PROVIDER, self.settings.EMBEDDING_MODEL)

    def index_chunks(
        self,
        items: List[Dict[str, Any]],
    ) -> int:
        """
        items: list of {chroma_id, content, user_id, workspace_id, document_id,
                        document_title, page_number, chunk_index, section_heading}
        """
        if not items:
            return 0
        texts = [item["content"] for item in items]
        embeddings = self.embedder.embed_texts(texts)

        ids = [item["chroma_id"] for item in items]
        metadatas = [
            {
                "user_id": str(item["user_id"]),
                "workspace_id": str(item["workspace_id"]),
                "document_id": str(item["document_id"]),
                "document_title": str(item["document_title"])[:400],
                "page_number": int(item["page_number"]),
                "chunk_index": int(item["chunk_index"]),
                "section_heading": str(item.get("section_heading") or "")[:300],
            }
            for item in items
        ]

        batch_size = 100
        for start in range(0, len(ids), batch_size):
            end = start + batch_size
            self._collection.upsert(
                ids=ids[start:end],
                embeddings=embeddings[start:end],
                documents=texts[start:end],
                metadatas=metadatas[start:end],
            )
        return len(ids)

    def delete_document(self, document_id: str, user_id: str) -> None:
        try:
            self._collection.delete(
                where={
                    "$and": [
                        {"document_id": {"$eq": document_id}},
                        {"user_id": {"$eq": user_id}},
                    ]
                }
            )
        except Exception as exc:
            logger.warning("Failed deleting vectors for doc %s: %s", document_id, exc)

    def update_document_title(self, document_id: str, user_id: str, new_title: str) -> None:
        if not new_title.strip():
            return
        try:
            res = self._collection.get(
                where={
                    "$and": [
                        {"document_id": {"$eq": document_id}},
                        {"user_id": {"$eq": user_id}},
                    ]
                },
                include=["metadatas"],
            )
            ids = res.get("ids") or []
            metas = res.get("metadatas") or []
            if not ids:
                return
            updated_metas = []
            clean_title = new_title.strip()[:400]
            for m in metas:
                copy_m = dict(m or {})
                copy_m["document_title"] = clean_title
                updated_metas.append(copy_m)
            self._collection.update(ids=ids, metadatas=updated_metas)
        except Exception as exc:
            logger.warning("Failed updating vector metadata title for doc %s: %s", document_id, exc)

    def query(
        self,
        query_text: str,
        user_id: str,
        workspace_id: str,
        document_ids: Optional[List[str]] = None,
        top_k: int = 8,
    ) -> List[Dict[str, Any]]:
        if not query_text.strip():
            return []

        conditions: List[Dict[str, Any]] = [
            {"user_id": {"$eq": user_id}},
            {"workspace_id": {"$eq": workspace_id}},
        ]
        if document_ids:
            conditions.append({"document_id": {"$in": document_ids}})

        where_filter: Dict[str, Any] = {"$and": conditions}
        query_vec = self.embedder.embed_texts([query_text])[0]

        try:
            res = self._collection.query(
                query_embeddings=[query_vec],
                n_results=max(1, top_k),
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )
        except Exception as exc:
            logger.warning("Chroma query returned empty or error: %s", exc)
            return []

        ids = (res.get("ids") or [[]])[0]
        docs = (res.get("documents") or [[]])[0]
        metas = (res.get("metadatas") or [[]])[0]
        dists = (res.get("distances") or [[]])[0]

        results: List[Dict[str, Any]] = []
        for cid, content, meta, dist in zip(ids, docs, metas, dists):
            similarity = max(0.0, min(1.0, 1.0 - float(dist)))
            results.append(
                {
                    "chunk_id": cid,
                    "content": content,
                    "document_id": meta.get("document_id", ""),
                    "document_title": meta.get("document_title", "Untitled Paper"),
                    "page_number": int(meta.get("page_number", 1)),
                    "section_heading": meta.get("section_heading", ""),
                    "score": round(similarity, 4),
                }
            )
        return results
