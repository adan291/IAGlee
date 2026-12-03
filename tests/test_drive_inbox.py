"""Tests de la bandeja AIGlee/Entrada (archivos subidos desde PicSwipe)."""
import threading
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app, limiter
from app.services import drive_inbox

pytestmark = pytest.mark.usefixtures("patch_router_creds")

INBOX_FILES = {
    "inbox1": [
        {"id": "p1", "name": "IMG_1.jpg", "mimeType": "image/jpeg", "parents": ["inbox1"],
         "createdTime": "2025-01-01T00:00:00Z", "imageMediaMetadata": {"time": "2019:07:14 10:00:00"}},
    ],
    "inbox2": [
        {"id": "v1", "name": "VID_1.mp4", "mimeType": "video/mp4", "parents": ["inbox2"],
         "createdTime": "2023-12-24T10:00:00Z"},
    ],
}


@pytest.fixture
def client():
    limiter._limiter.storage.reset()
    return TestClient(app)


def _patches(move_side_effect=None):
    return (
        patch("app.services.drive_inbox.find_inbox_folders",
              return_value=[{"id": "inbox1", "name": "Entrada"}, {"id": "inbox2", "name": "Entrada"}]),
        patch("app.services.drive_inbox.list_all_in_folder", side_effect=lambda c, fid: INBOX_FILES[fid]),
        patch("app.services.drive_organizer.get_or_create_folder", side_effect=lambda c, p: f"id:{p}"),
        patch("app.services.drive_organizer.move_file", side_effect=move_side_effect),
    )


def test_inbox_query_uses_property_not_name():
    assert "properties has { key='aiglee_role' and value='inbox' }" in drive_inbox.INBOX_QUERY
    assert "trashed = false" in drive_inbox.INBOX_QUERY


def test_process_inbox_organizes_all_inbox_folders():
    p1, p2, p3, p4 = _patches()
    with p1, p2, p3 as mkdir, p4 as move:
        result = drive_inbox.process_inbox(MagicMock())
    assert result["folders"] == 2 and result["moved"] == 2 and result["failed"] == 0
    assert {c.args[1] for c in move.call_args_list} == {"p1", "v1"}
    assert {c.args[1] for c in mkdir.call_args_list} == {"Imágenes/2019/Julio", "Videos/2023/Diciembre"}
    assert drive_inbox.status()["last_result"]["moved"] == 2


def test_process_inbox_continues_after_a_failure():
    def fail_on_p1(creds, file_id, folder_id, current_parents=None):
        if file_id == "p1":
            raise RuntimeError("cuota")

    p1, p2, p3, p4 = _patches(move_side_effect=fail_on_p1)
    with p1, p2, p3, p4:
        result = drive_inbox.process_inbox(MagicMock())
    assert result["moved"] == 1 and result["failed"] == 1


def test_concurrent_run_is_rejected():
    assert drive_inbox._lock.acquire(blocking=False)
    try:
        assert drive_inbox.process_inbox(MagicMock()) is None
    finally:
        drive_inbox._lock.release()


def test_scheduled_run_skips_without_google_and_never_raises():
    with patch("app.auth.get_credentials", return_value=None), \
         patch("app.services.drive_inbox.process_inbox") as proc:
        drive_inbox.run_scheduled()
    proc.assert_not_called()

    with patch("app.auth.get_credentials", return_value=MagicMock()), \
         patch("app.services.drive_inbox.process_inbox", side_effect=RuntimeError("sin red")):
        drive_inbox.run_scheduled()  # no debe propagar


def test_inbox_endpoints(client):
    p1, p2, p3, p4 = _patches()
    with p1, p2, p3, p4:
        resp = client.post("/drive/inbox/process")
    assert resp.status_code == 200
    assert resp.json()["data"]["moved"] == 2

    status = client.get("/drive/inbox").json()["data"]
    assert status["enabled"] is False  # INBOX_INTERVAL_MIN=0 en tests
    assert status["last_result"]["moved"] == 2


def test_inbox_endpoint_busy_returns_409(client):
    drive_inbox._lock.acquire()
    try:
        resp = client.post("/drive/inbox/process")
    finally:
        drive_inbox._lock.release()
    assert resp.status_code == 409
    assert resp.json()["code"] == "INBOX_BUSY"
