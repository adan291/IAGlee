"""Tests de propiedades para rate limiting en endpoints de IA."""

# Feature: workspace-hardening, Property 9: Rate limiting rechaza peticiones excedentes independientemente del provider

import os
import pytest
from unittest.mock import patch, MagicMock

# Set env vars BEFORE importing app modules (config.py calls validate_config() at import time)
os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client-id")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-client-secret")
os.environ.setdefault("AI_PROVIDER", "ollama")

from hypothesis import given, settings, strategies as st
from fastapi.testclient import TestClient
from app.main import app
from app.main import limiter


# --- Strategies ---

# Rate-limited AI endpoints with their HTTP methods and required payloads
RATE_LIMITED_ENDPOINTS = [
    ("POST", "/gmail/email/test-msg-123/classify", None),
    ("POST", "/gmail/auto-organize", None),
    ("POST", "/drive/auto-organize", None),
    ("POST", "/agents/email", {"task": "list", "params": {}, "confirmed": False}),
    ("POST", "/agents/drive", {"task": "list", "params": {}, "confirmed": False}),
    ("POST", "/agents/command", {"instruction": "test command"}),
    ("POST", "/agents/command/plan", {"instruction": "test plan"}),
    ("POST", "/command", {"instruction": "test command"}),
    ("POST", "/mcp/execute", {"tool_name": "test_tool", "arguments": {}}),
]

endpoint_strategy = st.sampled_from(RATE_LIMITED_ENDPOINTS)

ai_provider_strategy = st.sampled_from(["gemini", "ollama"])


def _reset_limiter() -> None:
    """Resetea el almacenamiento interno del rate limiter entre ejemplos de hypothesis."""
    limiter._limiter.storage.reset()


def _send_request(client: TestClient, method: str, path: str, json_body: dict | None) -> int:
    """Envía una petición al endpoint y retorna el status code."""
    if method == "POST":
        if json_body is not None:
            resp = client.post(path, json=json_body)
        else:
            resp = client.post(path)
    else:
        resp = client.get(path)
    return resp.status_code


# --- Property 9 Test ---

@settings(max_examples=100, deadline=None)
@given(
    endpoint=endpoint_strategy,
    ai_provider=ai_provider_strategy,
)
def test_rate_limiting_rejects_excess_requests(
    endpoint: tuple[str, str, dict | None],
    ai_provider: str,
) -> None:
    """Validates: Requirements 5.2, 5.5

    Para cualquier usuario (identificado por IP) y cualquier estado del provider
    de IA (Gemini u Ollama), al enviar más de 15 peticiones en un minuto a
    cualquier endpoint de IA, la petición número 16 debe ser rechazada con
    código HTTP 429.
    """
    # Feature: workspace-hardening, Property 9: Rate limiting rechaza peticiones excedentes independientemente del provider

    method, path, json_body = endpoint

    # Reset rate limiter state before each example
    _reset_limiter()

    # Mock credentials and endpoint logic to avoid real API calls
    mock_creds = MagicMock()
    mock_agent_result = MagicMock()
    mock_agent_result.to_dict.return_value = {"status": "ok", "steps": []}
    mock_agent_result.steps = []

    mock_agent_instance = MagicMock()
    mock_agent_instance.execute.return_value = mock_agent_result
    mock_agent_instance.get_info.return_value = {}

    mock_list_emails_result = {"emails": [], "nextPageToken": None, "totalEstimate": 0}

    # Los routers importan get_creds directamente: hay que parchearlo en cada uno
    with patch("app.deps.get_creds", return_value=mock_creds), \
         patch("app.routers.gmail.get_creds", return_value=mock_creds), \
         patch("app.routers.drive.get_creds", return_value=mock_creds), \
         patch("app.routers.agents.get_creds", return_value=mock_creds), \
         patch("app.routers.misc.get_creds", return_value=mock_creds), \
         patch("app.routers.misc.CommandAgent", return_value=mock_agent_instance), \
         patch("app.routers.gmail.list_emails", return_value=mock_list_emails_result), \
         patch("app.routers.gmail.get_email_content", return_value={"id": "1", "from": "a@b.com", "subject": "test", "body": "test"}), \
         patch("app.routers.gmail.classify_email", return_value={"category": "normal", "action": "keep"}), \
         patch("app.routers.drive.list_all_in_folder", return_value=[]), \
         patch("app.routers.drive._fast_classify", return_value={"suggested_folder": None}), \
         patch("app.routers.misc.load_rules", return_value={}), \
         patch("app.routers.agents.EmailAgent", return_value=mock_agent_instance), \
         patch("app.routers.agents.DriveAgent", return_value=mock_agent_instance), \
         patch("app.routers.agents.CommandAgent", return_value=mock_agent_instance), \
         patch("app.routers.misc.execute_tool", return_value={"result": "ok"}), \
         patch("app.routers.agents.load_rules", return_value={}), \
         patch("app.steering.loader.get_confirm_deletes", return_value=False), \
         patch.dict(os.environ, {"AI_PROVIDER": ai_provider}):

        client = TestClient(app)

        # Send 15 requests — all should be accepted (not 429)
        for i in range(15):
            status = _send_request(client, method, path, json_body)
            assert status != 429, (
                f"Request {i + 1}/15 was rejected with 429 but should be allowed. "
                f"Endpoint: {method} {path}, AI_PROVIDER: {ai_provider}"
            )

        # Request 16 must be rejected with 429
        status_16 = _send_request(client, method, path, json_body)
        assert status_16 == 429, (
            f"Request 16 returned {status_16} but expected 429. "
            f"Endpoint: {method} {path}, AI_PROVIDER: {ai_provider}"
        )


# --- Helper for Property 10 ---

def _send_request_full(client: TestClient, method: str, path: str, json_body: dict | None):
    """Envía una petición al endpoint y retorna el objeto Response completo."""
    if method == "POST":
        if json_body is not None:
            return client.post(path, json=json_body)
        else:
            return client.post(path)
    else:
        return client.get(path)


# --- Property 10 Test ---

# Feature: workspace-hardening, Property 10: Respuesta de rate limit incluye retry_after

@settings(max_examples=100, deadline=None)
@given(
    endpoint=endpoint_strategy,
)
def test_rate_limit_response_includes_retry_after(
    endpoint: tuple[str, str, dict | None],
) -> None:
    """Validates: Requirements 5.3

    Para cualquier petición rechazada por rate limiting, la respuesta debe tener
    código HTTP 429 y un cuerpo JSON con el campo retry_after conteniendo
    información sobre el tiempo de espera.
    """
    # Feature: workspace-hardening, Property 10: Respuesta de rate limit incluye retry_after

    method, path, json_body = endpoint

    # Reset rate limiter state before each example
    _reset_limiter()

    # Mock credentials and endpoint logic to avoid real API calls
    mock_creds = MagicMock()
    mock_agent_result = MagicMock()
    mock_agent_result.to_dict.return_value = {"status": "ok", "steps": []}
    mock_agent_result.steps = []

    mock_agent_instance = MagicMock()
    mock_agent_instance.execute.return_value = mock_agent_result
    mock_agent_instance.get_info.return_value = {}

    mock_list_emails_result = {"emails": [], "nextPageToken": None, "totalEstimate": 0}

    # Los routers importan get_creds directamente: hay que parchearlo en cada uno
    with patch("app.deps.get_creds", return_value=mock_creds), \
         patch("app.routers.gmail.get_creds", return_value=mock_creds), \
         patch("app.routers.drive.get_creds", return_value=mock_creds), \
         patch("app.routers.agents.get_creds", return_value=mock_creds), \
         patch("app.routers.misc.get_creds", return_value=mock_creds), \
         patch("app.routers.misc.CommandAgent", return_value=mock_agent_instance), \
         patch("app.routers.gmail.list_emails", return_value=mock_list_emails_result), \
         patch("app.routers.gmail.get_email_content", return_value={"id": "1", "from": "a@b.com", "subject": "test", "body": "test"}), \
         patch("app.routers.gmail.classify_email", return_value={"category": "normal", "action": "keep"}), \
         patch("app.routers.drive.list_all_in_folder", return_value=[]), \
         patch("app.routers.drive._fast_classify", return_value={"suggested_folder": None}), \
         patch("app.routers.misc.load_rules", return_value={}), \
         patch("app.routers.agents.EmailAgent", return_value=mock_agent_instance), \
         patch("app.routers.agents.DriveAgent", return_value=mock_agent_instance), \
         patch("app.routers.agents.CommandAgent", return_value=mock_agent_instance), \
         patch("app.routers.misc.execute_tool", return_value={"result": "ok"}), \
         patch("app.routers.agents.load_rules", return_value={}), \
         patch("app.steering.loader.get_confirm_deletes", return_value=False):

        client = TestClient(app)

        # Send 16 requests to trigger rate limiting
        for _ in range(16):
            _send_request(client, method, path, json_body)

        # The 17th request should definitely be rate-limited; get full response
        response = _send_request_full(client, method, path, json_body)

        assert response.status_code == 429, (
            f"Expected 429 but got {response.status_code}. "
            f"Endpoint: {method} {path}"
        )

        body = response.json()

        # Verify response has required fields per design spec
        assert "retry_after" in body, (
            f"429 response missing 'retry_after' field. Body: {body}. "
            f"Endpoint: {method} {path}"
        )

        # retry_after from slowapi is the rate limit description string (e.g. "15 per 1 minute")
        # It must be a non-empty string (truthy value)
        retry_after = body["retry_after"]
        assert retry_after, (
            f"'retry_after' field is empty or falsy: {retry_after!r}. "
            f"Endpoint: {method} {path}"
        )

        # Verify error structure fields
        assert body.get("status") == "error", (
            f"Expected status='error' but got {body.get('status')!r}. "
            f"Endpoint: {method} {path}"
        )

        assert body.get("code") == "RATE_LIMITED", (
            f"Expected code='RATE_LIMITED' but got {body.get('code')!r}. "
            f"Endpoint: {method} {path}"
        )



