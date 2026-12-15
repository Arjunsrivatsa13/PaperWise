from __future__ import annotations

from pathlib import Path

from tests.conftest import create_sample_academic_pdf


def test_rag_retrieval_citations_isolation_and_streaming_chat(test_client, tmp_path: Path):
    client = test_client["client"]
    vs = test_client["vector_store"]

    reg_a = client.post(
        "/api/auth/register",
        json={"email": "rag_a@edu.org", "full_name": "Rag A", "password": "Password123!"},
    ).json()
    headers_a = {"Authorization": f"Bearer {reg_a['access_token']}"}
    ws_a = client.get("/api/workspaces", headers=headers_a).json()[0]["id"]
    user_a_id = reg_a["user"]["id"]

    reg_b = client.post(
        "/api/auth/register",
        json={"email": "rag_b@edu.org", "full_name": "Rag B", "password": "Password123!"},
    ).json()
    headers_b = {"Authorization": f"Bearer {reg_b['access_token']}"}
    ws_b = client.get("/api/workspaces", headers=headers_b).json()[0]["id"]
    user_b_id = reg_b["user"]["id"]

    pdf_path = create_sample_academic_pdf(
        path=tmp_path / "scifact_rag.pdf",
        title="Graph-Enhanced Academic Retrieval",
        authors="Alice Smith",
        year=2025,
        abstract="We propose graph-enhanced retrieval over scholarly corpora.",
        methodology_text="Uses SciBERT dense embeddings with citation graph expansion.",
        results_text="Achieves 88.4% F1 on SciFact compared to 79.1% BM25 baseline.",
        limitations_text="Evaluated only on English papers.",
    )
    with open(pdf_path, "rb") as f:
        up = client.post(
            "/api/documents/upload",
            headers=headers_a,
            data={"workspace_id": ws_a},
            files=[("files", ("scifact_rag.pdf", f, "application/pdf"))],
        )
    assert up.status_code == 201
    doc_id = up.json()[0]["id"]

    # Direct vector isolation check: User A retrieves chunks; User B retrieves 0
    hits_a = vs.query("SciFact 88.4% F1 results", user_id=user_a_id, workspace_id=ws_a)
    hits_b = vs.query("SciFact 88.4% F1 results", user_id=user_b_id, workspace_id=ws_b)
    assert len(hits_a) > 0
    assert any(h["document_id"] == doc_id and h["page_number"] in (1, 2, 3) for h in hits_a)
    assert hits_b == []

    # Non-streaming chat with citations
    chat_res = client.post(
        "/api/chat",
        headers=headers_a,
        json={
            "workspace_id": ws_a,
            "message": "What F1 score did the pipeline achieve on SciFact?",
            "selected_document_ids": [doc_id],
            "stream": False,
        },
    )
    assert chat_res.status_code == 200
    chat_data = chat_res.json()
    assert "88.4%" in chat_data["message"]["content"]
    citations = chat_data["message"]["citations"]
    assert len(citations) > 0
    assert citations[0]["document_id"] == doc_id
    assert citations[0]["page_number"] >= 1

    # Streaming SSE chat
    stream_res = client.post(
        "/api/chat",
        headers=headers_a,
        json={
            "workspace_id": ws_a,
            "conversation_id": chat_data["conversation_id"],
            "message": "Explain the methodology briefly.",
            "selected_document_ids": [doc_id],
            "stream": True,
        },
    )
    assert stream_res.status_code == 200
    body_text = stream_res.text
    assert "event: meta" in body_text
    assert "event: delta" in body_text
    assert "event: done" in body_text

    # History persisted
    hist = client.get(f"/api/chat/history?workspace_id={ws_a}", headers=headers_a)
    assert hist.status_code == 200
    assert len(hist.json()) == 1
    assert len(hist.json()[0]["messages"]) == 4  # 2 user + 2 assistant

    # User B with no documents gets graceful insufficient-evidence response
    no_ev = client.post(
        "/api/chat",
        headers=headers_b,
        json={"workspace_id": ws_b, "message": "What did Paper A find?", "stream": False},
    )
    assert no_ev.status_code == 200
    assert "No processed research papers" in no_ev.json()["message"]["content"]


def test_real_semantic_paraphrase_and_multi_paper_diversity(tmp_path: Path):
    from app.config import Settings
    from app.services.embeddings import SentenceTransformerEmbedder, VectorStoreService
    from app.services.rag_pipeline import _rerank_chunks

    settings = Settings(
        CHROMA_DIR=str(tmp_path / "chroma_sem"),
        EMBEDDING_PROVIDER="sentence_transformers",
        EMBEDDING_MODEL="all-MiniLM-L6-v2",
    )
    vs = VectorStoreService(settings=settings, embedder=SentenceTransformerEmbedder("all-MiniLM-L6-v2"))
    vs.index_chunks(
        [
            {
                "chroma_id": "d1_c0",
                "content": "Evaluated exclusively on English biomedical abstracts; multilingual capability remains untested.",
                "user_id": "u1",
                "workspace_id": "w1",
                "document_id": "doc1",
                "document_title": "Paper One",
                "page_number": 4,
                "chunk_index": 0,
                "section_heading": "Limitations",
            },
            {
                "chroma_id": "d1_c1",
                "content": "Evaluated on English abstracts with zero non-English validation.",
                "user_id": "u1",
                "workspace_id": "w1",
                "document_id": "doc1",
                "document_title": "Paper One",
                "page_number": 5,
                "chunk_index": 1,
                "section_heading": "Discussion",
            },
            {
                "chroma_id": "d2_c0",
                "content": "Our cross-lingual transformer handles Spanish and German clinical notes effectively.",
                "user_id": "u1",
                "workspace_id": "w1",
                "document_id": "doc2",
                "document_title": "Paper Two",
                "page_number": 2,
                "chunk_index": 0,
                "section_heading": "Methodology",
            },
        ]
    )

    # Conceptual query with zero exact keyword overlap to "multilingual" or "Spanish"
    hits = vs.query("How well does the system work across different human languages?", user_id="u1", workspace_id="w1", top_k=6)
    assert len(hits) == 3
    assert all(h["score"] >= 0.14 for h in hits)

    diversified = _rerank_chunks(
        "How well does the system work across different human languages?",
        hits,
        top_k=2,
        ensure_doc_diversity=True,
    )
    assert {d["document_id"] for d in diversified} == {"doc1", "doc2"}

    # Out-of-domain query scores below semantic threshold
    off_topic = vs.query("How do I bake sourdough bread in a cast iron dutch oven?", user_id="u1", workspace_id="w1", top_k=3)
    assert all(h["score"] < 0.14 for h in off_topic)
