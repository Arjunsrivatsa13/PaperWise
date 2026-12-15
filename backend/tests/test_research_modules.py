from __future__ import annotations

from pathlib import Path

from tests.conftest import create_sample_academic_pdf


def test_end_to_end_research_intelligence_modules(test_client, tmp_path: Path):
    client = test_client["client"]

    reg = client.post(
        "/api/auth/register",
        json={"email": "intel@edu.org", "full_name": "Intel User", "password": "Password123!"},
    ).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}
    ws_id = client.get("/api/workspaces", headers=headers).json()[0]["id"]

    pdf1 = create_sample_academic_pdf(
        path=tmp_path / "paper1.pdf",
        title="Graph-Enhanced Academic Retrieval",
        authors="Alice Smith",
        year=2025,
        abstract="Graph retrieval for scholarly QA.",
        methodology_text="Uses SciBERT embeddings and citation graphs.",
        results_text="88.4% F1 on SciFact.",
        limitations_text="Evaluated only on English papers.",
    )
    pdf2 = create_sample_academic_pdf(
        path=tmp_path / "paper2.pdf",
        title="Sparse Cross-Encoder Reranking",
        authors="Carol Chen",
        year=2024,
        abstract="Low-latency sparse reranking for scientific papers.",
        methodology_text="BM25 candidate generation with DeBERTa reranking.",
        results_text="84.2% F1 on SciFact.",
        limitations_text="Small context window limits cross-section synthesis.",
    )

    with open(pdf1, "rb") as f1, open(pdf2, "rb") as f2:
        up = client.post(
            "/api/documents/upload",
            headers=headers,
            data={"workspace_id": ws_id},
            files=[
                ("files", ("paper1.pdf", f1, "application/pdf")),
                ("files", ("paper2.pdf", f2, "application/pdf")),
            ],
        )
    assert up.status_code == 201
    doc_ids = [d["id"] for d in up.json()]

    # 1. Research Analysis & Section Regeneration
    an = client.post("/api/research/analyze", headers=headers, json={"document_id": doc_ids[0]})
    assert an.status_code == 200
    assert an.json()["methodology"]["datasets"] == ["SciFact", "QASPER"]

    regen = client.post(
        f"/api/research/{doc_ids[0]}/regenerate-section",
        headers=headers,
        json={"section": "methodology"},
    )
    assert regen.status_code == 200
    assert "Regenerated hybrid" in regen.json()["methodology"]["methodology"]

    # 2. Multi-Paper Comparison + Export
    comp = client.post(
        "/api/comparison/create",
        headers=headers,
        json={"workspace_id": ws_id, "document_ids": doc_ids},
    )
    assert comp.status_code == 201
    comp_id = comp.json()["id"]
    assert len(comp.json()["comparison_data"]["numeric_metrics"]) == 1

    md_export = client.get(f"/api/comparison/{comp_id}/export?format=markdown", headers=headers)
    assert md_export.status_code == 200
    assert "Overall Comparative Synthesis" in md_export.text

    # 3. Research Gap Discovery
    gaps = client.post(
        "/api/gaps/discover",
        headers=headers,
        json={"workspace_id": ws_id, "document_ids": doc_ids},
    )
    assert gaps.status_code == 201
    gap_types = {g["gap_type"] for g in gaps.json()}
    assert "explicit_limitation" in gap_types
    assert "ai_inferred_opportunity" in gap_types

    # 4. Literature Review Generate (chronological), Edit, Section Regen, DOCX & PDF Export
    lit = client.post(
        "/api/literature/generate",
        headers=headers,
        json={
            "workspace_id": ws_id,
            "document_ids": doc_ids,
            "topic": "Evidence-Grounded Scientific Retrieval",
            "scope": "Compare dense graph and sparse reranking approaches.",
            "organization_style": "chronological",
        },
    )
    assert lit.status_code == 201
    rev_id = lit.json()["id"]
    assert len(lit.json()["sections"]) == 11

    edited = client.put(
        f"/api/literature/{rev_id}",
        headers=headers,
        json={"sections": {"conclusion": "Updated conclusion: α < 0.05 & F1 ≥ 88.4% — verified."}},
    )
    assert edited.status_code == 200
    assert "α < 0.05 & F1 ≥ 88.4%" in edited.json()["sections"]["conclusion"]

    lit_regen = client.post(
        f"/api/literature/{rev_id}/regenerate-section",
        headers=headers,
        json={"section": "introduction", "instructions": "Make it concise."},
    )
    assert lit_regen.status_code == 200
    assert "Refined literature review section" in lit_regen.json()["sections"]["introduction"]

    docx_res = client.get(f"/api/literature/{rev_id}/export?format=docx", headers=headers)
    assert docx_res.status_code == 200
    assert docx_res.content[:2] == b"PK"  # ZIP-based DOCX signature

    pdf_res = client.get(f"/api/literature/{rev_id}/export?format=pdf", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.content[:5] == b"%PDF-"

    # 5. Knowledge Graph
    kg = client.get(f"/api/knowledge-graph?workspace_id={ws_id}", headers=headers)
    assert kg.status_code == 200
    assert len(kg.json()["entities"]) >= 2
    assert len(kg.json()["relationships"]) >= 1

    # 6. Workspace Overview reflects persisted intelligence
    overview = client.get(f"/api/workspaces/{ws_id}/overview", headers=headers)
    assert overview.status_code == 200
    ov = overview.json()
    assert ov["total_papers"] == 2
    assert ov["processed_papers"] == 2
    assert ov["comparisons_count"] == 1
    assert ov["gaps_count"] >= 2
    assert ov["reviews_count"] == 1

    # 7. Delete comparison, gap, and literature review cleanly
    first_gap_id = gaps.json()[0]["id"]
    assert client.delete(f"/api/comparison/{comp_id}", headers=headers).status_code == 204
    assert client.delete(f"/api/gaps/{first_gap_id}", headers=headers).status_code == 204
    assert client.delete(f"/api/literature/{rev_id}", headers=headers).status_code == 204
