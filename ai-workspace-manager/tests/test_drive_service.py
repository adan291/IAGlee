"""Tests unitarios para error wrappers en drive_service.py."""

import json
from unittest.mock import MagicMock, patch

import pytest
from googleapiclient.errors import HttpError
from httplib2 import Response

from app.drive_service import (
    DriveServiceError,
    _handle_google_error,
    list_files,
    create_folder,
    move_file,
    delete_file,
    find_duplicates,
    get_or_create_folder,
)


def _make_http_error(status: int, reason: str = "error") -> HttpError:
    """Crea un HttpError simulado con el código de estado dado."""
    resp = Response({"status": str(status)})
    return HttpError(resp, json.dumps({"error": {"message": reason}}).encode())


class TestDriveServiceError:
    """Tests para la clase DriveServiceError."""

    def test_fields_stored(self) -> None:
        """Verifica que los campos se almacenan correctamente."""
        orig = ValueError("original")
        err = DriveServiceError(
            operation="list_files",
            resource_id="root",
            original_error=orig,
            status_code=401,
            hint="Necesitas re-autenticarte en /auth/login",
        )
        assert err.operation == "list_files"
        assert err.resource_id == "root"
        assert err.status_code == 401
        assert "re-autenticarte" in err.hint

    def test_message_contains_operation_and_resource(self) -> None:
        """Verifica que el mensaje incluye operación y recurso."""
        err = DriveServiceError(
            operation="delete_file",
            resource_id="file123",
            original_error=ValueError("x"),
            status_code=500,
            hint="Error genérico",
        )
        msg = str(err)
        assert "delete_file" in msg
        assert "file123" in msg


class TestHandleGoogleError:
    """Tests para _handle_google_error()."""

    def test_401_hint_reauth(self) -> None:
        """Error 401 produce hint de re-autenticación."""
        http_err = _make_http_error(401)
        with pytest.raises(DriveServiceError) as exc_info:
            _handle_google_error(http_err, "Drive", "list_files", "root")
        assert exc_info.value.status_code == 401
        assert "re-autenticarte" in exc_info.value.hint

    def test_403_hint_scope(self) -> None:
        """Error 403 produce hint de permisos/scope."""
        http_err = _make_http_error(403)
        with pytest.raises(DriveServiceError) as exc_info:
            _handle_google_error(http_err, "Drive", "move_file", "file1")
        assert exc_info.value.status_code == 403
        assert "permiso" in exc_info.value.hint.lower() or "scope" in exc_info.value.hint.lower()

    def test_429_hint_quota(self) -> None:
        """Error 429 produce hint de cuota excedida."""
        http_err = _make_http_error(429)
        with pytest.raises(DriveServiceError) as exc_info:
            _handle_google_error(http_err, "Drive", "create_folder", "NewFolder")
        assert exc_info.value.status_code == 429
        assert "cuota" in exc_info.value.hint.lower()

    def test_500_generic_hint(self) -> None:
        """Error 500 produce hint genérico con operación y recurso."""
        http_err = _make_http_error(500)
        with pytest.raises(DriveServiceError) as exc_info:
            _handle_google_error(http_err, "Drive", "delete_file", "file3")
        assert exc_info.value.status_code == 500
        assert "delete_file" in exc_info.value.hint
        assert "file3" in exc_info.value.hint

    def test_non_http_error(self) -> None:
        """Excepciones no-HttpError producen status_code 0 y hint genérico."""
        err = ConnectionError("timeout")
        with pytest.raises(DriveServiceError) as exc_info:
            _handle_google_error(err, "Drive", "list_files", "root")
        assert exc_info.value.status_code == 0
        assert "list_files" in exc_info.value.hint

    def test_chained_exception(self) -> None:
        """El error original se encadena como __cause__."""
        http_err = _make_http_error(401)
        with pytest.raises(DriveServiceError) as exc_info:
            _handle_google_error(http_err, "Drive", "list_files", "root")
        assert exc_info.value.__cause__ is http_err

    def test_logs_error(self) -> None:
        """Verifica que se registra el error con logger.error."""
        http_err = _make_http_error(401)
        with patch("app.drive_service.logger") as mock_logger:
            with pytest.raises(DriveServiceError):
                _handle_google_error(http_err, "Drive", "list_files", "root")
            mock_logger.error.assert_called_once()
            call_args = mock_logger.error.call_args
            assert "list_files" in str(call_args)
            assert "root" in str(call_args)


class TestPublicFunctionsWrapped:
    """Tests para verificar que las funciones públicas capturan excepciones."""

    def _mock_service_raising(self, status: int) -> MagicMock:
        """Crea un mock de servicio Drive que lanza HttpError."""
        http_err = _make_http_error(status)
        mock_service = MagicMock()
        mock_service.files.return_value.list.return_value.execute.side_effect = http_err
        mock_service.files.return_value.create.return_value.execute.side_effect = http_err
        mock_service.files.return_value.get.return_value.execute.side_effect = http_err
        mock_service.files.return_value.update.return_value.execute.side_effect = http_err
        return mock_service

    @patch("app.drive_service.get_drive_service")
    def test_list_files_wraps_error(self, mock_get_svc: MagicMock) -> None:
        """list_files relanza como DriveServiceError."""
        mock_get_svc.return_value = self._mock_service_raising(401)
        creds = MagicMock()
        with pytest.raises(DriveServiceError) as exc_info:
            list_files(creds, query="test")
        assert exc_info.value.operation == "list_files"
        assert exc_info.value.status_code == 401

    @patch("app.drive_service.get_drive_service")
    def test_create_folder_wraps_error(self, mock_get_svc: MagicMock) -> None:
        """create_folder relanza como DriveServiceError."""
        mock_get_svc.return_value = self._mock_service_raising(403)
        creds = MagicMock()
        with pytest.raises(DriveServiceError) as exc_info:
            create_folder(creds, "NewFolder")
        assert exc_info.value.operation == "create_folder"
        assert exc_info.value.resource_id == "NewFolder"

    @patch("app.drive_service.get_drive_service")
    def test_move_file_wraps_error(self, mock_get_svc: MagicMock) -> None:
        """move_file relanza como DriveServiceError."""
        mock_get_svc.return_value = self._mock_service_raising(429)
        creds = MagicMock()
        with pytest.raises(DriveServiceError) as exc_info:
            move_file(creds, "file1", "folder1")
        assert exc_info.value.operation == "move_file"
        assert "cuota" in exc_info.value.hint.lower()

    @patch("app.drive_service.get_drive_service")
    def test_delete_file_wraps_error(self, mock_get_svc: MagicMock) -> None:
        """delete_file relanza como DriveServiceError."""
        mock_get_svc.return_value = self._mock_service_raising(500)
        creds = MagicMock()
        with pytest.raises(DriveServiceError) as exc_info:
            delete_file(creds, "file2")
        assert exc_info.value.operation == "delete_file"

    @patch("app.drive_service.get_drive_service")
    def test_find_duplicates_wraps_error(self, mock_get_svc: MagicMock) -> None:
        """find_duplicates relanza como DriveServiceError."""
        mock_get_svc.return_value = self._mock_service_raising(401)
        creds = MagicMock()
        with pytest.raises(DriveServiceError) as exc_info:
            find_duplicates(creds)
        assert exc_info.value.operation == "list_files"
        assert exc_info.value.status_code == 401

    @patch("app.drive_service.get_drive_service")
    def test_get_or_create_folder_wraps_error(self, mock_get_svc: MagicMock) -> None:
        """get_or_create_folder relanza como DriveServiceError."""
        mock_get_svc.return_value = self._mock_service_raising(403)
        creds = MagicMock()
        with pytest.raises(DriveServiceError) as exc_info:
            get_or_create_folder(creds, "Legal/Contratos")
        assert exc_info.value.operation == "get_or_create_folder"
        assert exc_info.value.resource_id == "Legal/Contratos"

    @patch("app.drive_service.get_drive_service")
    def test_already_drive_service_error_not_double_wrapped(self, mock_get_svc: MagicMock) -> None:
        """DriveServiceError ya existente no se envuelve de nuevo."""
        original = DriveServiceError("test_op", "res1", ValueError("x"), 500, "hint")
        mock_service = MagicMock()
        mock_service.files.return_value.update.return_value.execute.side_effect = original
        mock_get_svc.return_value = mock_service
        creds = MagicMock()
        with pytest.raises(DriveServiceError) as exc_info:
            delete_file(creds, "file4")
        # Should be the original error, not double-wrapped
        assert exc_info.value.operation == "test_op"
