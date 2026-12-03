"""Tests unitarios para error wrappers en gmail_service.py."""

import json
from unittest.mock import MagicMock, patch

import pytest
from googleapiclient.errors import HttpError
from httplib2 import Response

from app.gmail_service import (
    GmailServiceError,
    _handle_google_error,
    list_emails,
    get_email_content,
    apply_label,
    archive_email,
    delete_email,
    get_or_create_label,
)


def _make_http_error(status: int, reason: str = "error") -> HttpError:
    """Crea un HttpError simulado con el código de estado dado."""
    resp = Response({"status": str(status)})
    return HttpError(resp, json.dumps({"error": {"message": reason}}).encode())


class TestGmailServiceError:
    """Tests para la clase GmailServiceError."""

    def test_fields_stored(self) -> None:
        """Verifica que los campos se almacenan correctamente."""
        orig = ValueError("original")
        err = GmailServiceError(
            operation="list_emails",
            resource_id="inbox",
            original_error=orig,
            status_code=401,
            hint="Necesitas re-autenticarte en /auth/login",
        )
        assert err.operation == "list_emails"
        assert err.resource_id == "inbox"
        assert err.status_code == 401
        assert "re-autenticarte" in err.hint

    def test_message_contains_operation_and_resource(self) -> None:
        """Verifica que el mensaje incluye operación y recurso."""
        err = GmailServiceError(
            operation="delete_email",
            resource_id="msg123",
            original_error=ValueError("x"),
            status_code=500,
            hint="Error genérico",
        )
        msg = str(err)
        assert "delete_email" in msg
        assert "msg123" in msg


class TestHandleGoogleError:
    """Tests para _handle_google_error()."""

    def test_401_hint_reauth(self) -> None:
        """Error 401 produce hint de re-autenticación."""
        http_err = _make_http_error(401)
        with pytest.raises(GmailServiceError) as exc_info:
            _handle_google_error(http_err, "Gmail", "list_emails", "inbox")
        assert exc_info.value.status_code == 401
        assert "re-autenticarte" in exc_info.value.hint

    def test_403_hint_scope(self) -> None:
        """Error 403 produce hint de permisos/scope."""
        http_err = _make_http_error(403)
        with pytest.raises(GmailServiceError) as exc_info:
            _handle_google_error(http_err, "Gmail", "apply_label", "msg1")
        assert exc_info.value.status_code == 403
        assert "permiso" in exc_info.value.hint.lower() or "scope" in exc_info.value.hint.lower()

    def test_429_hint_quota(self) -> None:
        """Error 429 produce hint de cuota excedida."""
        http_err = _make_http_error(429)
        with pytest.raises(GmailServiceError) as exc_info:
            _handle_google_error(http_err, "Gmail", "get_email_content", "msg2")
        assert exc_info.value.status_code == 429
        assert "cuota" in exc_info.value.hint.lower()

    def test_500_generic_hint(self) -> None:
        """Error 500 produce hint genérico con operación y recurso."""
        http_err = _make_http_error(500)
        with pytest.raises(GmailServiceError) as exc_info:
            _handle_google_error(http_err, "Gmail", "delete_email", "msg3")
        assert exc_info.value.status_code == 500
        assert "delete_email" in exc_info.value.hint
        assert "msg3" in exc_info.value.hint

    def test_non_http_error(self) -> None:
        """Excepciones no-HttpError producen status_code 0 y hint genérico."""
        err = ConnectionError("timeout")
        with pytest.raises(GmailServiceError) as exc_info:
            _handle_google_error(err, "Gmail", "list_emails", "inbox")
        assert exc_info.value.status_code == 0
        assert "list_emails" in exc_info.value.hint

    def test_chained_exception(self) -> None:
        """El error original se encadena como __cause__."""
        http_err = _make_http_error(401)
        with pytest.raises(GmailServiceError) as exc_info:
            _handle_google_error(http_err, "Gmail", "list_emails", "inbox")
        assert exc_info.value.__cause__ is http_err

    def test_logs_error(self) -> None:
        """Verifica que se registra el error con logger.error."""
        http_err = _make_http_error(401)
        with patch("app.gmail_service.logger") as mock_logger:
            with pytest.raises(GmailServiceError):
                _handle_google_error(http_err, "Gmail", "list_emails", "inbox")
            mock_logger.error.assert_called_once()
            call_args = mock_logger.error.call_args
            assert "list_emails" in str(call_args)
            assert "inbox" in str(call_args)


class TestPublicFunctionsWrapped:
    """Tests para verificar que las funciones públicas capturan excepciones."""

    def _mock_service_raising(self, status: int) -> MagicMock:
        """Crea un mock de servicio Gmail que lanza HttpError."""
        http_err = _make_http_error(status)
        mock_service = MagicMock()
        mock_service.users.return_value.messages.return_value.list.return_value.execute.side_effect = http_err
        mock_service.users.return_value.messages.return_value.get.return_value.execute.side_effect = http_err
        mock_service.users.return_value.messages.return_value.modify.return_value.execute.side_effect = http_err
        mock_service.users.return_value.messages.return_value.trash.return_value.execute.side_effect = http_err
        mock_service.users.return_value.labels.return_value.list.return_value.execute.side_effect = http_err
        return mock_service

    @patch("app.gmail_service.get_gmail_service")
    def test_list_emails_wraps_error(self, mock_get_svc: MagicMock) -> None:
        """list_emails relanza como GmailServiceError."""
        mock_get_svc.return_value = self._mock_service_raising(401)
        creds = MagicMock()
        with pytest.raises(GmailServiceError) as exc_info:
            list_emails(creds, query="test")
        assert exc_info.value.operation == "list_emails"
        assert exc_info.value.status_code == 401

    @patch("app.gmail_service.get_gmail_service")
    def test_get_email_content_wraps_error(self, mock_get_svc: MagicMock) -> None:
        """get_email_content relanza como GmailServiceError."""
        mock_get_svc.return_value = self._mock_service_raising(403)
        creds = MagicMock()
        with pytest.raises(GmailServiceError) as exc_info:
            get_email_content(creds, "msg123")
        assert exc_info.value.operation == "get_email_content"
        assert exc_info.value.resource_id == "msg123"

    @patch("app.gmail_service.get_gmail_service")
    def test_apply_label_wraps_error(self, mock_get_svc: MagicMock) -> None:
        """apply_label relanza como GmailServiceError."""
        mock_get_svc.return_value = self._mock_service_raising(429)
        creds = MagicMock()
        with pytest.raises(GmailServiceError) as exc_info:
            apply_label(creds, "msg1", "label1")
        assert exc_info.value.operation == "apply_label"
        assert "cuota" in exc_info.value.hint.lower()

    @patch("app.gmail_service.get_gmail_service")
    def test_archive_email_wraps_error(self, mock_get_svc: MagicMock) -> None:
        """archive_email relanza como GmailServiceError."""
        mock_get_svc.return_value = self._mock_service_raising(500)
        creds = MagicMock()
        with pytest.raises(GmailServiceError) as exc_info:
            archive_email(creds, "msg2")
        assert exc_info.value.operation == "archive_email"

    @patch("app.gmail_service.get_gmail_service")
    def test_delete_email_wraps_error(self, mock_get_svc: MagicMock) -> None:
        """delete_email relanza como GmailServiceError."""
        mock_get_svc.return_value = self._mock_service_raising(401)
        creds = MagicMock()
        with pytest.raises(GmailServiceError) as exc_info:
            delete_email(creds, "msg3")
        assert exc_info.value.operation == "delete_email"

    @patch("app.gmail_service.get_gmail_service")
    def test_get_or_create_label_wraps_error(self, mock_get_svc: MagicMock) -> None:
        """get_or_create_label relanza como GmailServiceError."""
        mock_get_svc.return_value = self._mock_service_raising(403)
        creds = MagicMock()
        with pytest.raises(GmailServiceError) as exc_info:
            get_or_create_label(creds, "TestLabel")
        assert exc_info.value.operation == "get_or_create_label"
        assert exc_info.value.resource_id == "TestLabel"

    @patch("app.gmail_service.get_gmail_service")
    def test_already_gmail_service_error_not_double_wrapped(self, mock_get_svc: MagicMock) -> None:
        """GmailServiceError ya existente no se envuelve de nuevo."""
        original = GmailServiceError("test_op", "res1", ValueError("x"), 500, "hint")
        mock_service = MagicMock()
        mock_service.users.return_value.messages.return_value.trash.return_value.execute.side_effect = original
        mock_get_svc.return_value = mock_service
        creds = MagicMock()
        with pytest.raises(GmailServiceError) as exc_info:
            delete_email(creds, "msg4")
        # Should be the original error, not double-wrapped
        assert exc_info.value.operation == "test_op"


class TestGetEmailContentFields:
    """Tests para los nuevos campos body_html y to en get_email_content."""

    def _build_mock_service(self, msg_payload: dict) -> MagicMock:
        """Crea un mock de servicio Gmail que retorna un mensaje con el payload dado."""
        mock_service = MagicMock()
        mock_service.users.return_value.messages.return_value.get.return_value.execute.return_value = {
            "id": "msg_test",
            "payload": msg_payload,
            "labelIds": ["INBOX"],
        }
        return mock_service

    @patch("app.gmail_service.get_gmail_service")
    def test_returns_body_html_from_multipart(self, mock_get_svc: MagicMock) -> None:
        """get_email_content retorna body_html cuando hay parte text/html."""
        import base64
        plain_data = base64.urlsafe_b64encode(b"texto plano").decode()
        html_data = base64.urlsafe_b64encode(b"<p>hola</p>").decode()
        payload = {
            "headers": [
                {"name": "From", "value": "a@b.com"},
                {"name": "To", "value": "c@d.com"},
                {"name": "Subject", "value": "Test"},
                {"name": "Date", "value": "Mon, 1 Jan 2024"},
            ],
            "parts": [
                {"mimeType": "text/plain", "body": {"data": plain_data}},
                {"mimeType": "text/html", "body": {"data": html_data}},
            ],
        }
        mock_get_svc.return_value = self._build_mock_service(payload)
        result = get_email_content(MagicMock(), "msg_test")
        assert result["body"] == "texto plano"
        assert result["body_html"] == "<p>hola</p>"

    @patch("app.gmail_service.get_gmail_service")
    def test_returns_empty_body_html_when_no_html_part(self, mock_get_svc: MagicMock) -> None:
        """get_email_content retorna body_html vacío cuando no hay parte HTML."""
        import base64
        plain_data = base64.urlsafe_b64encode(b"solo texto").decode()
        payload = {
            "headers": [
                {"name": "From", "value": "a@b.com"},
                {"name": "Subject", "value": "Test"},
                {"name": "Date", "value": "Mon, 1 Jan 2024"},
            ],
            "parts": [
                {"mimeType": "text/plain", "body": {"data": plain_data}},
            ],
        }
        mock_get_svc.return_value = self._build_mock_service(payload)
        result = get_email_content(MagicMock(), "msg_test")
        assert result["body"] == "solo texto"
        assert result["body_html"] == ""

    @patch("app.gmail_service.get_gmail_service")
    def test_returns_to_header(self, mock_get_svc: MagicMock) -> None:
        """get_email_content retorna el campo to de las cabeceras."""
        import base64
        plain_data = base64.urlsafe_b64encode(b"contenido").decode()
        payload = {
            "headers": [
                {"name": "From", "value": "sender@test.com"},
                {"name": "To", "value": "recipient@test.com"},
                {"name": "Subject", "value": "Asunto"},
                {"name": "Date", "value": "Mon, 1 Jan 2024"},
            ],
            "parts": [
                {"mimeType": "text/plain", "body": {"data": plain_data}},
            ],
        }
        mock_get_svc.return_value = self._build_mock_service(payload)
        result = get_email_content(MagicMock(), "msg_test")
        assert result["to"] == "recipient@test.com"

    @patch("app.gmail_service.get_gmail_service")
    def test_returns_empty_to_when_missing(self, mock_get_svc: MagicMock) -> None:
        """get_email_content retorna to vacío cuando no hay cabecera To."""
        import base64
        plain_data = base64.urlsafe_b64encode(b"contenido").decode()
        payload = {
            "headers": [
                {"name": "From", "value": "sender@test.com"},
                {"name": "Subject", "value": "Asunto"},
                {"name": "Date", "value": "Mon, 1 Jan 2024"},
            ],
            "parts": [
                {"mimeType": "text/plain", "body": {"data": plain_data}},
            ],
        }
        mock_get_svc.return_value = self._build_mock_service(payload)
        result = get_email_content(MagicMock(), "msg_test")
        assert result["to"] == ""

    @patch("app.gmail_service.get_gmail_service")
    def test_payload_without_parts_returns_empty_body_html(self, mock_get_svc: MagicMock) -> None:
        """get_email_content retorna body_html vacío para payload sin partes."""
        import base64
        body_data = base64.urlsafe_b64encode(b"cuerpo simple").decode()
        payload = {
            "headers": [
                {"name": "From", "value": "a@b.com"},
                {"name": "To", "value": "c@d.com"},
                {"name": "Subject", "value": "Test"},
                {"name": "Date", "value": "Mon, 1 Jan 2024"},
            ],
            "body": {"data": body_data},
        }
        mock_get_svc.return_value = self._build_mock_service(payload)
        result = get_email_content(MagicMock(), "msg_test")
        assert result["body"] == "cuerpo simple"
        assert result["body_html"] == ""
        assert result["to"] == "c@d.com"
