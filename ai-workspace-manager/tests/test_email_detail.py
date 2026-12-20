"""Tests de propiedades para extracción de cuerpo HTML en get_email_content."""

# Feature: email-detail-view, Property 7: Extracción de cuerpo HTML

import base64
from unittest.mock import MagicMock, patch

from hypothesis import given, settings, strategies as st

from app.gmail_service import get_email_content


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# Texto plano no vacío (caracteres imprimibles UTF-8 seguros)
plain_text_strategy = st.text(
    alphabet=st.characters(
        whitelist_categories=("L", "N", "P", "Z"),
        blacklist_characters="\x00",
    ),
    min_size=1,
    max_size=200,
).filter(lambda s: s.strip() != "")

# Contenido HTML no vacío con etiquetas básicas
html_content_strategy = st.text(
    alphabet=st.characters(
        whitelist_categories=("L", "N", "P", "Z"),
        blacklist_characters="\x00",
    ),
    min_size=1,
    max_size=200,
).filter(lambda s: s.strip() != "").map(lambda s: f"<p>{s}</p>")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_multipart_payload(plain_text: str, html_text: str) -> dict:
    """Construye un payload MIME multipart con partes text/plain y text/html."""
    plain_b64 = base64.urlsafe_b64encode(plain_text.encode("utf-8")).decode("ascii")
    html_b64 = base64.urlsafe_b64encode(html_text.encode("utf-8")).decode("ascii")
    return {
        "headers": [
            {"name": "From", "value": "test@example.com"},
            {"name": "To", "value": "dest@example.com"},
            {"name": "Subject", "value": "Test Subject"},
            {"name": "Date", "value": "Mon, 1 Jan 2024 00:00:00 +0000"},
        ],
        "parts": [
            {"mimeType": "text/plain", "body": {"data": plain_b64}},
            {"mimeType": "text/html", "body": {"data": html_b64}},
        ],
    }


def _build_mock_service(payload: dict) -> MagicMock:
    """Crea un mock del servicio Gmail que retorna un mensaje con el payload dado."""
    mock_service = MagicMock()
    mock_service.users.return_value.messages.return_value.get.return_value.execute.return_value = {
        "id": "msg_test",
        "payload": payload,
        "labelIds": ["INBOX"],
    }
    return mock_service


# ---------------------------------------------------------------------------
# Property test
# ---------------------------------------------------------------------------


@settings(max_examples=100)
@given(
    plain_text=plain_text_strategy,
    html_text=html_content_strategy,
)
@patch("app.gmail_service.get_gmail_service")
def test_get_email_content_extracts_both_body_and_body_html(
    mock_get_svc: MagicMock,
    plain_text: str,
    html_text: str,
) -> None:
    """Validates: Requirements 3.1, 3.2

    **Propiedad 7: Extracción de cuerpo HTML en backend**

    Para cualquier mensaje con partes MIME text/plain y text/html,
    get_email_content debe retornar ambos campos (body y body_html)
    con contenido no vacío que coincida con los datos originales.
    """
    payload = _build_multipart_payload(plain_text, html_text)
    mock_get_svc.return_value = _build_mock_service(payload)

    result = get_email_content(MagicMock(), "msg_test")

    # Ambos campos deben estar presentes y no vacíos
    assert "body" in result, "El resultado debe contener el campo 'body'"
    assert "body_html" in result, "El resultado debe contener el campo 'body_html'"
    assert result["body"] != "", "body no debe estar vacío para payload con text/plain"
    assert result["body_html"] != "", "body_html no debe estar vacío para payload con text/html"

    # El contenido decodificado debe coincidir con los datos originales
    assert result["body"] == plain_text, (
        f"body mismatch: expected {plain_text!r}, got {result['body']!r}"
    )
    assert result["body_html"] == html_text, (
        f"body_html mismatch: expected {html_text!r}, got {result['body_html']!r}"
    )
