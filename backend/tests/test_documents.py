from __future__ import annotations

from pathlib import Path

from tests.conftest import create_sample_academic_pdf


def _auth_header(client, email: str, name: str = "Tester") -> tuple[dict, str]:
    res = client.post(
        "/api/auth/register",
        json={"email": email, "full_name": name, "password": "Password123!"},
    )
    token = res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    ws = client.get("/api/workspaces", headers=headers).json()[0]["id"]
    return headers, ws


def test_document_upload_preview_delete_and_user_isolation(test_client, tmp_path: Path):
    client = test_client["client"]
    headers_a, ws_a = _auth_header(client, "usera@lab.edu", "User A")
    headers_b, _ws_b = _auth_header(client, "userb@lab.edu", "User B")

    pdf_a = create_sample_academic_pdf(
        path=tmp_path / "a.pdf",
        title="Neural Theorem Proving",
        authors="A. Researcher",
        year=2024,
        abstract="We study neural theorem proving in Lean 4.",
        methodology_text="Transformer policy networks trained via RL.",
        results_text="Solves 62% of MiniF2F benchmark problems.",
        limitations_text="High GPU memory consumption during tree search.",
    )

    with open(pdf_a, "rb") as f:
        upload = client.post(
            "/api/documents/upload",
            headers=headers_a,
            data={"workspace_id": ws_a},
            files=[("files", ("a.pdf", f, "application/pdf"))],
        )
    assert upload.status_code == 201
    doc_id = upload.json()[0]["id"]

    # Check status & preview for owner
    status_res = client.get(f"/api/documents/{doc_id}/status", headers=headers_a)
    assert status_res.status_code == 200
    assert status_res.json()["processing_status"] == "completed"

    preview = client.get(f"/api/documents/{doc_id}/preview", headers=headers_a)
    assert preview.status_code == 200
    assert preview.json()["page_count"] == 3

    # User B must NOT be able to access, preview, or delete User A's document
    assert client.get(f"/api/documents/{doc_id}", headers=headers_b).status_code == 404
    assert client.get(f"/api/documents/{doc_id}/preview", headers=headers_b).status_code == 404
    assert client.delete(f"/api/documents/{doc_id}", headers=headers_b).status_code == 404

    # Owner deletes document -> file & DB & vectors cleaned up
    del_res = client.delete(f"/api/documents/{doc_id}", headers=headers_a)
    assert del_res.status_code == 204
    assert client.get(f"/api/documents/{doc_id}", headers=headers_a).status_code == 404


def test_workspace_deletion_cleans_up_files_and_vectors(test_client, tmp_path: Path):
    client = test_client["client"]
    vs = test_client["vector_store"]
    headers, _ = _auth_header(client, "wsdel@lab.edu", "WS Deleter")

    ws = client.post("/api/workspaces", headers=headers, json={"name": "Disposable WS"}).json()
    ws_id = ws["id"]

    pdf_path = create_sample_academic_pdf(
        path=tmp_path / "ws_del.pdf",
        title="Workspace Cleanup Paper",
        authors="A. Tester",
        year=2025,
        abstract="Testing full vector and disk cleanup upon workspace deletion.",
        methodology_text="Uses dense indexing.",
        results_text="Cleanly removes artifacts.",
        limitations_text="None.",
    )
    with open(pdf_path, "rb") as f:
        up = client.post(
            "/api/documents/upload",
            headers=headers,
            data={"workspace_id": ws_id},
            files=[("files", ("ws_del.pdf", f, "application/pdf"))],
        )
    assert up.status_code == 201
    doc_id = up.json()[0]["id"]

    # Confirm file exists in upload dir before deletion
    upload_files = list((Path(test_client["settings"].UPLOAD_DIR)).rglob(f"{doc_id}_*"))
    assert len(upload_files) == 1

    del_ws = client.delete(f"/api/workspaces/{ws_id}", headers=headers)
    assert del_ws.status_code == 204

    # Confirm file on disk and vectors in ChromaDB are gone
    upload_files_after = list((Path(test_client["settings"].UPLOAD_DIR)).rglob(f"{doc_id}_*"))
    assert upload_files_after == []
    assert vs.query("Workspace Cleanup Paper", user_id="any", workspace_id=ws_id) == []
