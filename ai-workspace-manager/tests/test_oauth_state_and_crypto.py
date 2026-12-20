"""Tests del state OAuth (anti-CSRF + PKCE) y del cifrado de tokens."""
import os
import sqlite3
from unittest.mock import patch

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client-id")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-client-secret")
os.environ.setdefault("AI_PROVIDER", "ollama")

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app import crypto, oauth_state
from app.cache import encrypt_plaintext_tokens, init_db, load_token, save_token


# --- oauth_state ---

def test_state_is_single_use():
    state = oauth_state.new_state()
    oauth_state.remember(state, "google", "verifier-123")
    assert oauth_state.consume(state, "google") == "verifier-123"
    with pytest.raises(oauth_state.InvalidOAuthState):
        oauth_state.consume(state, "google")


@pytest.mark.parametrize("state", [None, "", "desconocido"])
def test_missing_or_unknown_state_is_rejected(state):
    with pytest.raises(oauth_state.InvalidOAuthState):
        oauth_state.consume(state, "google")


def test_state_for_other_provider_is_rejected():
    state = oauth_state.new_state()
    oauth_state.remember(state, "microsoft")
    with pytest.raises(oauth_state.InvalidOAuthState):
        oauth_state.consume(state, "google")


def test_expired_state_is_rejected():
    state = oauth_state.new_state()
    with patch("app.oauth_state.time.time", return_value=1000.0):
        oauth_state.remember(state, "google")
    with patch("app.oauth_state.time.time", return_value=1000.0 + oauth_state.STATE_TTL_SECONDS + 1):
        with pytest.raises(oauth_state.InvalidOAuthState):
            oauth_state.consume(state, "google")


def test_login_url_includes_registered_state():
    from app.auth import get_auth_url
    from urllib.parse import parse_qs, urlparse

    query = parse_qs(urlparse(get_auth_url()).query)
    state = query["state"][0]
    assert "code_challenge" in query
    assert oauth_state.consume(state, "google")  # devuelve el code_verifier


def _fake_flow(granted):
    from unittest.mock import MagicMock

    flow = MagicMock()
    flow.credentials.granted_scopes = granted
    flow.credentials.scopes = granted
    return flow


def test_extra_scopes_are_accepted():
    """Google añade drive.file (concedido a PicSwipe en el mismo proyecto): no es un error."""
    import os
    from app import auth
    from app.config import GOOGLE_SCOPES

    assert os.environ.get("OAUTHLIB_RELAX_TOKEN_SCOPE") == "1"
    state = oauth_state.new_state()
    oauth_state.remember(state, "google", "v")
    granted = GOOGLE_SCOPES + ["https://www.googleapis.com/auth/drive.file"]
    with patch("app.auth.create_auth_flow", return_value=_fake_flow(granted)):
        assert auth.exchange_code("code", state) is not None


def test_missing_scopes_are_rejected():
    from app import auth
    from app.config import GOOGLE_SCOPES

    state = oauth_state.new_state()
    oauth_state.remember(state, "google", "v")
    granted = [s for s in GOOGLE_SCOPES if "drive" not in s]
    with patch("app.auth.create_auth_flow", return_value=_fake_flow(granted)):
        with pytest.raises(auth.MissingScopesError) as exc:
            auth.exchange_code("code", state)
    assert exc.value.missing == ["https://www.googleapis.com/auth/drive"]


def test_callback_without_valid_state_returns_400():
    from app.main import app

    client = TestClient(app)
    resp = client.get("/auth/callback?code=abc&state=falso", follow_redirects=False)
    assert resp.status_code == 400


# --- crypto ---

@pytest.fixture
def fresh_key(monkeypatch):
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    crypto._fernet.cache_clear()
    yield
    crypto._fernet.cache_clear()


def test_encrypt_roundtrip(fresh_key):
    enc = crypto.encrypt("secreto")
    assert enc != "secreto" and crypto.is_encrypted(enc)
    assert crypto.decrypt(enc) == "secreto"
    assert crypto.encrypt(enc) == enc  # idempotente
    assert crypto.decrypt("texto-en-claro") == "texto-en-claro"
    assert crypto.encrypt(None) is None and crypto.encrypt("") == ""


def test_tokens_are_stored_encrypted(fresh_key, tmp_path):
    db = tmp_path / "cache.db"
    with patch("app.cache.DB_PATH", db):
        init_db()
        save_token("google", {"token": "at", "refresh_token": "rt", "client_secret": "cs",
                              "client_id": "cid", "scopes": ["s"], "provider": "google"})
        raw = sqlite3.connect(db).execute(
            "SELECT access_token, refresh_token, client_secret FROM tokens_v2").fetchone()
        assert all(crypto.is_encrypted(v) for v in raw)
        loaded = load_token("google")
    assert (loaded["token"], loaded["refresh_token"], loaded["client_secret"]) == ("at", "rt", "cs")


def test_plaintext_tokens_are_migrated(fresh_key, tmp_path):
    db = tmp_path / "cache.db"
    with patch("app.cache.DB_PATH", db):
        init_db()
        conn = sqlite3.connect(db)
        conn.execute(
            """INSERT INTO tokens_v2 (provider_id, access_token, refresh_token, client_secret,
               provider_name, updated_at) VALUES ('google', 'at', 'rt', 'cs', 'google', 0)""")
        conn.commit()
        encrypt_plaintext_tokens()
        raw = conn.execute(
            "SELECT access_token, refresh_token, client_secret FROM tokens_v2").fetchone()
        assert all(crypto.is_encrypted(v) for v in raw)
        assert load_token("google")["refresh_token"] == "rt"
