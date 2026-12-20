"""Tests de la protección de la API local (API key, origen y host)."""
import pytest
from fastapi import FastAPI
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.testclient import TestClient

from app.security import LocalApiProtectionMiddleware

FRONTEND = "http://localhost:3000"


def _make_client(api_key: str = "clave-secreta") -> TestClient:
    app = FastAPI()

    @app.get("/gmail/emails")
    def emails():
        return {"ok": True}

    @app.post("/command")
    def command():
        return {"ok": True}

    @app.get("/auth/callback")
    def callback():
        return {"ok": True}

    app.add_middleware(LocalApiProtectionMiddleware, api_key=api_key, allowed_origins=[FRONTEND])
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "testserver"])
    return TestClient(app)


def test_rejects_missing_api_key():
    resp = _make_client().get("/gmail/emails")
    assert resp.status_code == 401
    assert resp.json()["code"] == "INVALID_API_KEY"


def test_rejects_wrong_api_key():
    assert _make_client().get("/gmail/emails", headers={"X-API-Key": "otra"}).status_code == 401


def test_accepts_valid_api_key():
    assert _make_client().get("/gmail/emails", headers={"X-API-Key": "clave-secreta"}).status_code == 200


def test_oauth_callback_is_public():
    assert _make_client().get("/auth/callback").status_code == 200


@pytest.mark.parametrize("headers", [
    {"Origin": "https://evil.example"},
    {"Sec-Fetch-Site": "cross-site"},
])
def test_rejects_cross_site_writes_even_with_key(headers):
    resp = _make_client().post("/command", headers={"X-API-Key": "clave-secreta", **headers})
    assert resp.status_code == 403


def test_accepts_same_origin_write():
    resp = _make_client().post("/command", headers={"X-API-Key": "clave-secreta", "Origin": FRONTEND})
    assert resp.status_code == 200


def test_rejects_unknown_host():
    resp = _make_client().get("/gmail/emails", headers={"X-API-Key": "clave-secreta", "Host": "evil.example"})
    assert resp.status_code == 400


def test_disabled_when_no_api_key_configured():
    assert _make_client(api_key="").get("/gmail/emails").status_code == 200
