"""Tests para MultiProviderEmailService."""
from unittest.mock import MagicMock, patch

import pytest

from app.providers.base import AuthCredentials, EmailMessage
from app.providers.credential_resolver import CredentialResolver, ResolvedCredentials
from app.providers.exceptions import ProviderNotConnectedError
from app.services.multi_email import MultiProviderEmailService


@pytest.fixture
def mock_resolver() -> MagicMock:
    """Mock de CredentialResolver."""
    return MagicMock(spec=CredentialResolver)


@pytest.fixture
def service(mock_resolver: MagicMock) -> MultiProviderEmailService:
    """Instancia de MultiProviderEmailService con resolver mockeado."""
    return MultiProviderEmailService(credential_resolver=mock_resolver)


def _make_resolved(provider_id: str) -> ResolvedCredentials:
    """Crea un ResolvedCredentials de prueba."""
    return ResolvedCredentials(
        provider_id=provider_id,
        credentials=AuthCredentials(
            provider=provider_id,
            access_token=f"token_{provider_id}",
            refresh_token=f"refresh_{provider_id}",
        ),
        is_expired=False,
    )


def _make_email_message(msg_id: str, subject: str, date: str) -> EmailMessage:
    """Crea un EmailMessage de prueba."""
    return EmailMessage(
        id=msg_id,
        subject=subject,
        sender="test@example.com",
        to=["recipient@example.com"],
        date=date,
        body="Test body",
        snippet="Test snippet",
        labels=["INBOX"],
        is_read=True,
    )


class TestListEmailsSingleProvider:
    """Tests para list_emails con proveedor específico."""

    def test_returns_emails_from_specified_provider(
        self, service: MultiProviderEmailService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que retorna emails solo del proveedor especificado."""
        mock_resolver.resolve.return_value = _make_resolved("google")

        mock_email_provider = MagicMock()
        mock_email_provider.list_emails.return_value = {
            "emails": [
                {"id": "1", "subject": "Test", "date": "2024-01-15T10:00:00Z"},
                {"id": "2", "subject": "Test 2", "date": "2024-01-14T10:00:00Z"},
            ],
            "nextPageToken": "token_abc",
            "totalEstimate": 100,
        }

        with patch("app.services.multi_email.registry") as mock_registry:
            mock_registry.get_email.return_value = mock_email_provider
            result = service.list_emails(provider="google", query="test", max_results=10)

        mock_resolver.resolve.assert_called_once_with("google")
        mock_registry.get_email.assert_called_once_with("google")
        assert len(result["emails"]) == 2
        assert all(e["provider"] == "google" for e in result["emails"])
        assert result["nextPageToken"] == "token_abc"

    def test_raises_when_provider_not_connected(
        self, service: MultiProviderEmailService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que lanza ProviderNotConnectedError si el proveedor no está conectado."""
        mock_resolver.resolve.side_effect = ProviderNotConnectedError("microsoft")

        with pytest.raises(ProviderNotConnectedError) as exc_info:
            service.list_emails(provider="microsoft")

        assert exc_info.value.provider_id == "microsoft"

    def test_passes_query_params_to_provider(
        self, service: MultiProviderEmailService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que pasa los parámetros de consulta al proveedor."""
        mock_resolver.resolve.return_value = _make_resolved("google")

        mock_email_provider = MagicMock()
        mock_email_provider.list_emails.return_value = {
            "emails": [],
            "nextPageToken": None,
            "totalEstimate": 0,
        }

        with patch("app.services.multi_email.registry") as mock_registry:
            mock_registry.get_email.return_value = mock_email_provider
            service.list_emails(
                provider="google", query="is:unread", max_results=50, page_token="page2"
            )

        mock_email_provider.list_emails.assert_called_once_with(
            mock_resolver.resolve.return_value.credentials,
            "is:unread",
            50,
            "page2",
        )


class TestListEmailsAggregated:
    """Tests para list_emails sin proveedor (agregación)."""

    def test_aggregates_from_all_providers(
        self, service: MultiProviderEmailService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que agrega emails de todos los proveedores conectados."""
        mock_resolver.resolve_all.return_value = [
            _make_resolved("google"),
            _make_resolved("microsoft"),
        ]

        google_provider = MagicMock()
        google_provider.list_emails.return_value = {
            "emails": [
                {"id": "g1", "subject": "Gmail 1", "date": "2024-01-15T10:00:00Z"},
            ],
            "nextPageToken": None,
            "totalEstimate": 1,
        }

        ms_provider = MagicMock()
        ms_provider.list_emails.return_value = {
            "emails": [
                {"id": "m1", "subject": "Outlook 1", "date": "2024-01-16T10:00:00Z"},
            ],
            "nextPageToken": None,
            "totalEstimate": 1,
        }

        with patch("app.services.multi_email.registry") as mock_registry:
            mock_registry.get_email.side_effect = lambda name: (
                google_provider if name == "google" else ms_provider
            )
            result = service.list_emails(provider=None)

        mock_resolver.resolve_all.assert_called_once_with("email")
        assert len(result["emails"]) == 2
        # Verificar que ambos proveedores están representados
        providers = {e["provider"] for e in result["emails"]}
        assert providers == {"google", "microsoft"}

    def test_aggregated_results_sorted_by_date_descending(
        self, service: MultiProviderEmailService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que los resultados agregados están ordenados por fecha descendente."""
        mock_resolver.resolve_all.return_value = [
            _make_resolved("google"),
            _make_resolved("microsoft"),
        ]

        google_provider = MagicMock()
        google_provider.list_emails.return_value = {
            "emails": [
                {"id": "g1", "subject": "Old Gmail", "date": "Mon, 13 Jan 2024 08:00:00 +0000"},
                {"id": "g2", "subject": "New Gmail", "date": "Wed, 15 Jan 2024 10:00:00 +0000"},
            ],
            "nextPageToken": None,
            "totalEstimate": 2,
        }

        ms_provider = MagicMock()
        ms_provider.list_emails.return_value = {
            "emails": [
                {"id": "m1", "subject": "Middle Outlook", "date": "Tue, 14 Jan 2024 12:00:00 +0000"},
            ],
            "nextPageToken": None,
            "totalEstimate": 1,
        }

        with patch("app.services.multi_email.registry") as mock_registry:
            mock_registry.get_email.side_effect = lambda name: (
                google_provider if name == "google" else ms_provider
            )
            result = service.list_emails(provider=None)

        emails = result["emails"]
        assert len(emails) == 3
        # Orden esperado: g2 (15 Jan), m1 (14 Jan), g1 (13 Jan)
        assert emails[0]["id"] == "g2"
        assert emails[1]["id"] == "m1"
        assert emails[2]["id"] == "g1"

    def test_raises_when_any_provider_disconnected(
        self, service: MultiProviderEmailService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que lanza error si algún proveedor no está conectado (fail-closed)."""
        mock_resolver.resolve_all.side_effect = ProviderNotConnectedError("microsoft")

        with pytest.raises(ProviderNotConnectedError) as exc_info:
            service.list_emails(provider=None)

        assert exc_info.value.provider_id == "microsoft"

    def test_each_email_has_provider_field(
        self, service: MultiProviderEmailService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que cada email en la respuesta incluye el campo 'provider'."""
        mock_resolver.resolve_all.return_value = [
            _make_resolved("google"),
        ]

        google_provider = MagicMock()
        google_provider.list_emails.return_value = {
            "emails": [
                {"id": "g1", "subject": "Test", "date": "2024-01-15T10:00:00Z"},
                {"id": "g2", "subject": "Test 2", "date": "2024-01-14T10:00:00Z"},
            ],
            "nextPageToken": None,
            "totalEstimate": 2,
        }

        with patch("app.services.multi_email.registry") as mock_registry:
            mock_registry.get_email.return_value = google_provider
            result = service.list_emails(provider=None)

        for email in result["emails"]:
            assert "provider" in email
            assert email["provider"] == "google"


class TestGetEmail:
    """Tests para get_email."""

    def test_returns_email_with_provider_field(
        self, service: MultiProviderEmailService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que retorna el email con campo 'provider'."""
        mock_resolver.resolve.return_value = _make_resolved("google")

        mock_email_provider = MagicMock()
        mock_email_provider.get_email.return_value = _make_email_message(
            "msg_123", "Test Subject", "2024-01-15T10:00:00Z"
        )

        with patch("app.services.multi_email.registry") as mock_registry:
            mock_registry.get_email.return_value = mock_email_provider
            result = service.get_email(provider="google", msg_id="msg_123")

        assert result["id"] == "msg_123"
        assert result["subject"] == "Test Subject"
        assert result["provider"] == "google"
        assert result["sender"] == "test@example.com"
        assert result["to"] == ["recipient@example.com"]

    def test_raises_when_provider_not_connected(
        self, service: MultiProviderEmailService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que lanza error si el proveedor no está conectado."""
        mock_resolver.resolve.side_effect = ProviderNotConnectedError("microsoft")

        with pytest.raises(ProviderNotConnectedError) as exc_info:
            service.get_email(provider="microsoft", msg_id="msg_456")

        assert exc_info.value.provider_id == "microsoft"

    def test_uses_correct_provider_instance(
        self, service: MultiProviderEmailService, mock_resolver: MagicMock
    ) -> None:
        """Verifica que usa la instancia correcta del proveedor."""
        resolved = _make_resolved("microsoft")
        mock_resolver.resolve.return_value = resolved

        mock_email_provider = MagicMock()
        mock_email_provider.get_email.return_value = _make_email_message(
            "ms_msg_1", "Outlook Email", "2024-01-15T10:00:00Z"
        )

        with patch("app.services.multi_email.registry") as mock_registry:
            mock_registry.get_email.return_value = mock_email_provider
            result = service.get_email(provider="microsoft", msg_id="ms_msg_1")

        mock_resolver.resolve.assert_called_once_with("microsoft")
        mock_registry.get_email.assert_called_once_with("microsoft")
        mock_email_provider.get_email.assert_called_once_with(
            resolved.credentials, "ms_msg_1"
        )
        assert result["provider"] == "microsoft"


class TestDefaultResolver:
    """Tests para la creación por defecto del resolver."""

    def test_creates_default_resolver_when_none_provided(self) -> None:
        """Verifica que crea un CredentialResolver por defecto."""
        service = MultiProviderEmailService()
        assert isinstance(service._resolver, CredentialResolver)

    def test_uses_injected_resolver(self, mock_resolver: MagicMock) -> None:
        """Verifica que usa el resolver inyectado."""
        service = MultiProviderEmailService(credential_resolver=mock_resolver)
        assert service._resolver is mock_resolver
