"""Tests de la organización de Drive por tipo y fecha (plan + ejecución)."""
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.main import app, limiter
from app.routers.drive import _fast_classify

pytestmark = pytest.mark.usefixtures("patch_router_creds")

FILES = [
    {"id": "f1", "name": "IMG_1.jpg", "mimeType": "image/jpeg", "parents": ["root"],
     "createdTime": "2025-01-10T10:00:00Z", "imageMediaMetadata": {"time": "2019:07:14 10:22:31"}},
    {"id": "f2", "name": "captura.png", "mimeType": "image/png", "parents": ["root"],
     "createdTime": "2024-03-05T10:00:00Z"},
    {"id": "f3", "name": "factura.pdf", "mimeType": "application/pdf", "parents": ["root"],
     "createdTime": "2024-03-05T10:00:00Z"},
    {"id": "d1", "name": "Carpeta", "mimeType": "application/vnd.google-apps.folder", "parents": ["root"]},
    {"id": "f4", "name": "raro.xyz", "mimeType": "application/octet-stream", "parents": ["root"]},
]


@pytest.fixture
def client():
    limiter._limiter.storage.reset()
    return TestClient(app)


def test_photo_uses_capture_date_over_upload_date():
    r = _fast_classify("a.jpg", "image/jpeg", "2025-01-10T10:00:00Z", "2019:07:14 10:22:31")
    assert r["suggested_folder"] == "Imágenes/2019/Julio"
    assert r["date_source"] == "captura"


@pytest.mark.parametrize("taken", ["", "0000:00:00 00:00:00", "basura"])
def test_photo_falls_back_to_upload_date(taken):
    r = _fast_classify("a.jpg", "image/jpeg", "2024-03-05T10:00:00Z", taken)
    assert r["suggested_folder"] == "Imágenes/2024/Marzo"
    assert r["date_source"] == "subida"


def test_dry_run_is_default_and_moves_nothing(client):
    with patch("app.routers.drive.list_all_in_folder", return_value=FILES), \
         patch("app.services.drive_organizer.move_file") as move, \
         patch("app.services.drive_organizer.get_or_create_folder") as mkdir:
        resp = client.post("/drive/auto-organize")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["dry_run"] is True
    assert {i["id"]: i["target_folder"] for i in data["items"]} == {
        "f1": "Imágenes/2019/Julio", "f2": "Imágenes/2024/Marzo", "f3": "Documentos/PDFs",
    }
    move.assert_not_called()
    mkdir.assert_not_called()


def test_only_media_filters_documents(client):
    with patch("app.routers.drive.list_all_in_folder", return_value=FILES):
        data = client.post("/drive/auto-organize", json={"only_media": True}).json()["data"]
    assert {i["id"] for i in data["items"]} == {"f1", "f2"}


def test_execute_respects_exclusions_and_continues_on_error(client):
    def fake_move(creds, file_id, folder_id, current_parents=None):
        if file_id == "f2":
            raise RuntimeError("cuota")

    with patch("app.routers.drive.list_all_in_folder", return_value=FILES), \
         patch("app.services.drive_organizer.move_file", side_effect=fake_move) as move, \
         patch("app.services.drive_organizer.get_or_create_folder", side_effect=lambda c, p: f"id:{p}") as mkdir:
        data = client.post("/drive/auto-organize", json={
            "dry_run": False, "exclude_ids": ["f3"],
        }).json()["data"]

    assert data["moved"] == 1 and data["failed"] == 1 and data["processed"] == 2
    moved_ids = [c.args[1] for c in move.call_args_list]
    assert "f3" not in moved_ids
    # Los padres del listado se reutilizan: no hace falta otra llamada a la API
    assert move.call_args_list[0].kwargs["current_parents"] == ["root"]
    assert mkdir.call_count == 2


@pytest.mark.parametrize("folder_id", ["x' or 1=1 or '", "a b", ""])
def test_rejects_invalid_folder_id(client, folder_id):
    resp = client.post("/drive/auto-organize", json={"folder_id": folder_id})
    assert resp.status_code == 422
