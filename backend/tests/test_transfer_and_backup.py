from pathlib import Path

import pytest
from fastapi.testclient import TestClient


def test_diagnostic_import_is_idempotent(client: TestClient) -> None:
    first = client.post("/api/import/diagnostic")
    second = client.post("/api/import/diagnostic")
    assert first.status_code == 200
    assert first.json()["created"] >= 10
    assert second.json()["created"] == 0
    assert second.json()["skipped"] == first.json()["created"]

    exported = client.get("/api/export/json")
    assert exported.status_code == 200
    assert exported.json()["format"] == "cultura-local"
    assert len(exported.json()["items"]) == first.json()["created"]


def test_backup_and_restore_requires_confirmation(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from backend.app.api import transfer

    backup_dir = tmp_path / "backups"
    monkeypatch.setattr(transfer.get_settings(), "backup_dir", backup_dir)

    backup = client.post("/api/backups")
    assert backup.status_code == 201
    backup_id = backup.json()["id"]
    assert (backup_dir / f"{backup_id}.db").is_file()

    denied = client.post(
        f"/api/backups/{backup_id}/restore",
        json={"confirmation": "no"},
    )
    assert denied.status_code == 422
