"""A run is created from several uploaded files and started in a server-allocated workspace the request only labels."""
from pathlib import Path


def test_a_run_from_two_uploaded_files_starts_and_reports(client, tmp_path: Path):
    upload = [("files", (name, text.encode(), "text/plain"))
              for name, text in (("doc1.txt", "Product Requirements Document"), ("doc2.txt", "Technical context"))]

    created = client.post("/api/runs", files=upload)
    assert created.status_code == 201, created.text
    run_id = created.json()["run_id"]

    started = client.post(f"/api/runs/{run_id}/start", json={
        "workspace_label": "e2e-artifacts", "allow_subdirectories": True, "reviewer": "Test Reviewer"})
    assert started.status_code == 202, started.text
    assert client.get(f"/api/runs/{run_id}").status_code == 200
