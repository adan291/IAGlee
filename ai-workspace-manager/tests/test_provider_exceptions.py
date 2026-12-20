"""Tests para las excepciones personalizadas del sistema multi-proveedor."""

import pytest

from app.providers.exceptions import (
    ProviderNotConnectedError,
    ProviderRequiredError,
    TokenRefreshError,
)


class TestProviderNotConnectedError:
    """Tests para ProviderNotConnectedError."""

    def test_stores_provider_id(self) -> None:
        err = ProviderNotConnectedError("google")
        assert err.provider_id == "google"

    def test_message_includes_provider_id(self) -> None:
        err = ProviderNotConnectedError("microsoft")
        assert "microsoft" in str(err)
        assert str(err) == "Provider 'microsoft' is not connected"

    def test_is_exception(self) -> None:
        err = ProviderNotConnectedError("google")
        assert isinstance(err, Exception)

    def test_can_be_raised_and_caught(self) -> None:
        with pytest.raises(ProviderNotConnectedError) as exc_info:
            raise ProviderNotConnectedError("google")
        assert exc_info.value.provider_id == "google"


class TestTokenRefreshError:
    """Tests para TokenRefreshError."""

    def test_stores_provider_id_and_reason(self) -> None:
        err = TokenRefreshError("google", "invalid_grant")
        assert err.provider_id == "google"
        assert err.reason == "invalid_grant"

    def test_message_includes_provider_and_reason(self) -> None:
        err = TokenRefreshError("microsoft", "token_expired")
        assert str(err) == "Token refresh failed for 'microsoft': token_expired"

    def test_is_exception(self) -> None:
        err = TokenRefreshError("google", "network_error")
        assert isinstance(err, Exception)

    def test_can_be_raised_and_caught(self) -> None:
        with pytest.raises(TokenRefreshError) as exc_info:
            raise TokenRefreshError("microsoft", "revoked")
        assert exc_info.value.provider_id == "microsoft"
        assert exc_info.value.reason == "revoked"


class TestProviderRequiredError:
    """Tests para ProviderRequiredError."""

    def test_stores_operation(self) -> None:
        err = ProviderRequiredError("move")
        assert err.operation == "move"

    def test_message_includes_operation(self) -> None:
        err = ProviderRequiredError("delete")
        assert str(err) == "Explicit provider required for 'delete' operation"

    def test_is_exception(self) -> None:
        err = ProviderRequiredError("rename")
        assert isinstance(err, Exception)

    def test_can_be_raised_and_caught(self) -> None:
        with pytest.raises(ProviderRequiredError) as exc_info:
            raise ProviderRequiredError("move")
        assert exc_info.value.operation == "move"
