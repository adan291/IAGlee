"""Tests de propiedades para errores de servicios Google con contexto."""

# Feature: workspace-hardening, Property 6: Errores de servicios Google contienen contexto de operación y recurso

import json

import pytest
from hypothesis import given, settings, strategies as st
from googleapiclient.errors import HttpError
from httplib2 import Response

from app.gmail_service import GmailServiceError
from app.gmail_service import _handle_google_error as gmail_handle_error
from app.drive_service import DriveServiceError
from app.drive_service import _handle_google_error as drive_handle_error


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# Non-empty text for operation names and resource IDs
operation_strategy = st.text(
    alphabet=st.characters(whitelist_categories=("L", "N", "P")),
    min_size=1,
    max_size=40,
).filter(lambda s: s.strip() != "")

resource_id_strategy = st.text(
    alphabet=st.characters(whitelist_categories=("L", "N", "P")),
    min_size=1,
    max_size=60,
).filter(lambda s: s.strip() != "")

# HTTP status codes relevant to the error handler
http_status_strategy = st.sampled_from([401, 403, 429, 500])

# Service selector: Gmail or Drive
service_strategy = st.sampled_from(["Gmail", "Drive"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_http_error(status: int) -> HttpError:
    """Crea un HttpError simulado con el código de estado dado."""
    resp = Response({"status": str(status)})
    return HttpError(resp, json.dumps({"error": {"message": "test error"}}).encode())


def _call_handler(service: str, error: Exception, operation: str, resource_id: str):
    """Invoca el handler correcto según el servicio y retorna la excepción capturada."""
    if service == "Gmail":
        with pytest.raises(GmailServiceError) as exc_info:
            gmail_handle_error(error, service, operation, resource_id)
        return exc_info.value
    else:
        with pytest.raises(DriveServiceError) as exc_info:
            drive_handle_error(error, service, operation, resource_id)
        return exc_info.value


# ---------------------------------------------------------------------------
# Property tests
# ---------------------------------------------------------------------------


@settings(max_examples=150)
@given(
    service=service_strategy,
    operation=operation_strategy,
    resource_id=resource_id_strategy,
    status_code=http_status_strategy,
)
def test_error_contains_operation_and_resource(
    service: str,
    operation: str,
    resource_id: str,
    status_code: int,
) -> None:
    """Validates: Requirements 3.1, 3.2

    Para cualquier operación de Gmail o Drive y cualquier identificador de
    recurso, cuando la API de Google lanza una excepción, el error relanzado
    por el servicio debe contener el nombre de la operación y el identificador
    del recurso en su mensaje.
    """
    http_err = _make_http_error(status_code)
    exc = _call_handler(service, http_err, operation, resource_id)

    # The error object must carry operation and resource_id
    assert exc.operation == operation, (
        f"operation mismatch: expected {operation!r}, got {exc.operation!r}"
    )
    assert exc.resource_id == resource_id, (
        f"resource_id mismatch: expected {resource_id!r}, got {exc.resource_id!r}"
    )
    # The string representation must include both
    msg = str(exc)
    assert operation in msg, f"operation {operation!r} not in message: {msg}"
    assert resource_id in msg, f"resource_id {resource_id!r} not in message: {msg}"


@settings(max_examples=150)
@given(
    service=service_strategy,
    operation=operation_strategy,
    resource_id=resource_id_strategy,
)
def test_401_error_includes_reauth_hint(
    service: str,
    operation: str,
    resource_id: str,
) -> None:
    """Validates: Requirements 3.3, 3.4

    Para errores HTTP 401, el error relanzado debe incluir una indicación de
    re-autenticación.
    """
    http_err = _make_http_error(401)
    exc = _call_handler(service, http_err, operation, resource_id)

    assert exc.status_code == 401
    assert "re-autenticarte" in exc.hint.lower(), (
        f"hint for 401 should mention re-authentication, got: {exc.hint}"
    )


@settings(max_examples=150)
@given(
    service=service_strategy,
    operation=operation_strategy,
    resource_id=resource_id_strategy,
)
def test_403_error_includes_permission_hint(
    service: str,
    operation: str,
    resource_id: str,
) -> None:
    """Validates: Requirements 3.5, 3.6

    Para errores HTTP 403, el error relanzado debe mencionar permisos o scope.
    """
    http_err = _make_http_error(403)
    exc = _call_handler(service, http_err, operation, resource_id)

    assert exc.status_code == 403
    hint_lower = exc.hint.lower()
    assert "permiso" in hint_lower or "scope" in hint_lower, (
        f"hint for 403 should mention permiso/scope, got: {exc.hint}"
    )


@settings(max_examples=150)
@given(
    service=service_strategy,
    operation=operation_strategy,
    resource_id=resource_id_strategy,
)
def test_429_error_includes_quota_hint(
    service: str,
    operation: str,
    resource_id: str,
) -> None:
    """Validates: Requirements 3.7, 3.8

    Para errores HTTP 429, el error relanzado debe indicar cuota excedida.
    """
    http_err = _make_http_error(429)
    exc = _call_handler(service, http_err, operation, resource_id)

    assert exc.status_code == 429
    assert "cuota" in exc.hint.lower(), (
        f"hint for 429 should mention cuota, got: {exc.hint}"
    )


@settings(max_examples=150)
@given(
    service=service_strategy,
    operation=operation_strategy,
    resource_id=resource_id_strategy,
)
def test_other_status_error_includes_operation_and_resource_in_hint(
    service: str,
    operation: str,
    resource_id: str,
) -> None:
    """Validates: Requirements 3.1, 3.2

    Para códigos HTTP distintos de 401, 403 y 429 (ej: 500), el hint genérico
    debe contener la operación y el recurso.
    """
    http_err = _make_http_error(500)
    exc = _call_handler(service, http_err, operation, resource_id)

    assert exc.status_code == 500
    assert operation in exc.hint, (
        f"hint for 500 should contain operation {operation!r}, got: {exc.hint}"
    )
    assert resource_id in exc.hint, (
        f"hint for 500 should contain resource_id {resource_id!r}, got: {exc.hint}"
    )


@settings(max_examples=150)
@given(
    service=service_strategy,
    operation=operation_strategy,
    resource_id=resource_id_strategy,
    status_code=http_status_strategy,
)
def test_error_status_code_matches_http_error(
    service: str,
    operation: str,
    resource_id: str,
    status_code: int,
) -> None:
    """Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8

    El status_code del error relanzado debe coincidir con el código HTTP del
    error original de la API de Google.
    """
    http_err = _make_http_error(status_code)
    exc = _call_handler(service, http_err, operation, resource_id)

    assert exc.status_code == status_code, (
        f"status_code mismatch: expected {status_code}, got {exc.status_code}"
    )
