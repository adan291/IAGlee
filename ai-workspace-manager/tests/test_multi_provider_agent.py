"""Tests para MultiProviderAgent — ejecución scoped y agregada."""
import pytest
from unittest.mock import MagicMock, patch

from app.agents.multi_provider_agent import MultiProviderAgent
from app.agents.base_agent import BaseAgent, AgentResult
from app.providers.base import AuthCredentials
from app.providers.credential_resolver import ResolvedCredentials
from app.providers.exceptions import ProviderNotConnectedError


@pytest.fixture
def mock_credential_resolver():
    """Crea un CredentialResolver mock."""
    resolver = MagicMock()
    resolver.resolve.return_value = ResolvedCredentials(
        provider_id="google",
        credentials=AuthCredentials(
            provider="google",
            access_token="fake-token",
            refresh_token="fake-refresh",
        ),
        is_expired=False,
    )
    return resolver


@pytest.fixture
def agent(mock_credential_resolver):
    """Crea una instancia de MultiProviderAgent con mocks."""
    return MultiProviderAgent(
        credentials=None,
        credential_resolver=mock_credential_resolver,
    )


class TestMultiProviderAgentInheritance:
    """Verifica que MultiProviderAgent hereda correctamente de BaseAgent."""

    def test_is_subclass_of_base_agent(self):
        assert issubclass(MultiProviderAgent, BaseAgent)

    def test_has_name_attribute(self):
        assert MultiProviderAgent.name == "multi_provider"

    def test_has_description(self):
        assert MultiProviderAgent.description != ""

    def test_available_tasks_returns_list(self, agent):
        tasks = agent.available_tasks()
        assert isinstance(tasks, list)
        assert len(tasks) > 0
        assert "list_emails" in tasks
        assert "list_files" in tasks


class TestProviderScopedExecution:
    """Verifica ejecución scoped (un solo proveedor)."""

    def test_execute_with_provider_param_targets_single_provider(
        self, agent, mock_credential_resolver
    ):
        """Req 6.2: Cuando params contiene 'provider', ejecuta solo en ese proveedor."""
        mock_provider = MagicMock()
        mock_provider.list_emails.return_value = {"emails": [{"id": "1"}]}

        with patch("app.agents.multi_provider_agent.registry") as mock_registry:
            mock_registry.get_email.return_value = mock_provider

            result = agent.execute("list_emails", {"provider": "google"})

        assert isinstance(result, AgentResult)
        assert len(result.steps) == 1
        assert result.steps[0]["provider"] == "google"
        assert result.steps[0]["success"] is True

    def test_scoped_execution_all_steps_reference_same_provider(
        self, agent, mock_credential_resolver
    ):
        """Req 6.2, 6.5: Todos los pasos referencian el proveedor especificado."""
        mock_provider = MagicMock()
        mock_provider.list_emails.return_value = {"emails": []}

        with patch("app.agents.multi_provider_agent.registry") as mock_registry:
            mock_registry.get_email.return_value = mock_provider

            result = agent.execute("list_emails", {"provider": "microsoft"})

        for step in result.steps:
            assert "provider" in step
            assert step["provider"] == "microsoft"

    def test_scoped_execution_provider_not_connected(
        self, agent, mock_credential_resolver
    ):
        """Req 6.4: Si el proveedor no está conectado, captura el error."""
        mock_credential_resolver.resolve.side_effect = ProviderNotConnectedError("microsoft")

        result = agent.execute("list_emails", {"provider": "microsoft"})

        assert len(result.steps) == 1
        assert result.steps[0]["success"] is False
        assert result.steps[0]["provider"] == "microsoft"
        assert "no está conectado" in result.steps[0]["result"]


class TestAggregatedExecution:
    """Verifica ejecución agregada (todos los proveedores)."""

    def test_execute_without_provider_targets_all_connected(
        self, agent, mock_credential_resolver
    ):
        """Req 6.1: Sin provider param, ejecuta en todos los conectados."""
        mock_google = MagicMock()
        mock_google.list_emails.return_value = {"emails": [{"id": "g1"}]}
        mock_ms = MagicMock()
        mock_ms.list_emails.return_value = {"emails": [{"id": "m1"}]}

        mock_credential_resolver.resolve.side_effect = [
            ResolvedCredentials(
                provider_id="google",
                credentials=AuthCredentials(provider="google", access_token="t1"),
            ),
            ResolvedCredentials(
                provider_id="microsoft",
                credentials=AuthCredentials(provider="microsoft", access_token="t2"),
            ),
        ]

        with patch("app.agents.multi_provider_agent.registry") as mock_registry:
            mock_registry.get_connected_email_providers.return_value = [
                ("google", mock_google),
                ("microsoft", mock_ms),
            ]

            result = agent.execute("list_emails", {})

        assert len(result.steps) == 2
        providers_in_steps = {s["provider"] for s in result.steps}
        assert "google" in providers_in_steps
        assert "microsoft" in providers_in_steps

    def test_aggregated_results_in_single_agent_result(
        self, agent, mock_credential_resolver
    ):
        """Req 6.3: Agrega resultados de todos los proveedores en un solo AgentResult."""
        mock_google = MagicMock()
        mock_google.list_files.return_value = [{"id": "f1"}]
        mock_ms = MagicMock()
        mock_ms.list_files.return_value = [{"id": "f2"}, {"id": "f3"}]

        mock_credential_resolver.resolve.side_effect = [
            ResolvedCredentials(
                provider_id="google",
                credentials=AuthCredentials(provider="google", access_token="t1"),
            ),
            ResolvedCredentials(
                provider_id="microsoft",
                credentials=AuthCredentials(provider="microsoft", access_token="t2"),
            ),
        ]

        with patch("app.agents.multi_provider_agent.registry") as mock_registry:
            mock_registry.get_connected_storage_providers.return_value = [
                ("google", mock_google),
                ("microsoft", mock_ms),
            ]

            result = agent.execute("list_files", {})

        assert isinstance(result, AgentResult)
        assert result.agent_name == "multi_provider"
        assert len(result.steps) == 2


class TestPartialFailureHandling:
    """Verifica manejo de fallos parciales (fail-open)."""

    def test_partial_failure_continues_for_remaining_providers(
        self, agent, mock_credential_resolver
    ):
        """Req 6.4: Si un proveedor falla, continúa con los demás."""
        mock_google = MagicMock()
        mock_google.list_emails.side_effect = Exception("Google API error")
        mock_ms = MagicMock()
        mock_ms.list_emails.return_value = {"emails": [{"id": "m1"}]}

        mock_credential_resolver.resolve.side_effect = [
            ResolvedCredentials(
                provider_id="google",
                credentials=AuthCredentials(provider="google", access_token="t1"),
            ),
            ResolvedCredentials(
                provider_id="microsoft",
                credentials=AuthCredentials(provider="microsoft", access_token="t2"),
            ),
        ]

        with patch("app.agents.multi_provider_agent.registry") as mock_registry:
            mock_registry.get_connected_email_providers.return_value = [
                ("google", mock_google),
                ("microsoft", mock_ms),
            ]

            result = agent.execute("list_emails", {})

        assert len(result.steps) == 2
        # Google failed
        google_step = next(s for s in result.steps if s["provider"] == "google")
        assert google_step["success"] is False
        assert "Error" in google_step["result"]
        # Microsoft succeeded
        ms_step = next(s for s in result.steps if s["provider"] == "microsoft")
        assert ms_step["success"] is True

    def test_partial_failure_reports_error_details(
        self, agent, mock_credential_resolver
    ):
        """Req 6.4: Los fallos incluyen detalles del error."""
        mock_google = MagicMock()
        mock_google.list_emails.side_effect = RuntimeError("Connection timeout")

        mock_credential_resolver.resolve.return_value = ResolvedCredentials(
            provider_id="google",
            credentials=AuthCredentials(provider="google", access_token="t1"),
        )

        with patch("app.agents.multi_provider_agent.registry") as mock_registry:
            mock_registry.get_connected_email_providers.return_value = [
                ("google", mock_google),
            ]

            result = agent.execute("list_emails", {})

        assert result.steps[0]["success"] is False
        assert "Connection timeout" in result.steps[0]["result"]

    def test_all_providers_fail_marks_result_as_failed(
        self, agent, mock_credential_resolver
    ):
        """Cuando todos los proveedores fallan, el resultado es 'failed'."""
        mock_google = MagicMock()
        mock_google.list_emails.side_effect = Exception("Google error")
        mock_ms = MagicMock()
        mock_ms.list_emails.side_effect = Exception("Microsoft error")

        mock_credential_resolver.resolve.side_effect = [
            ResolvedCredentials(
                provider_id="google",
                credentials=AuthCredentials(provider="google", access_token="t1"),
            ),
            ResolvedCredentials(
                provider_id="microsoft",
                credentials=AuthCredentials(provider="microsoft", access_token="t2"),
            ),
        ]

        with patch("app.agents.multi_provider_agent.registry") as mock_registry:
            mock_registry.get_connected_email_providers.return_value = [
                ("google", mock_google),
                ("microsoft", mock_ms),
            ]

            result = agent.execute("list_emails", {})

        assert result.status == "failed"


class TestProviderFieldInStepResults:
    """Verifica que cada step result incluye el campo 'provider'."""

    def test_step_results_always_include_provider_field(
        self, agent, mock_credential_resolver
    ):
        """Req 6.5: Cada step result incluye un campo 'provider'."""
        mock_provider = MagicMock()
        mock_provider.list_emails.return_value = {"emails": []}

        with patch("app.agents.multi_provider_agent.registry") as mock_registry:
            mock_registry.get_email.return_value = mock_provider

            result = agent.execute("list_emails", {"provider": "google"})

        for step in result.steps:
            assert "provider" in step
            assert step["provider"] != ""

    def test_failed_steps_include_provider_field(
        self, agent, mock_credential_resolver
    ):
        """Req 6.5: Incluso los pasos fallidos incluyen el campo 'provider'."""
        mock_credential_resolver.resolve.side_effect = ProviderNotConnectedError("google")

        result = agent.execute("list_emails", {"provider": "google"})

        for step in result.steps:
            assert "provider" in step
            assert step["provider"] == "google"


class TestNoConnectedProviders:
    """Verifica comportamiento cuando no hay proveedores conectados."""

    def test_no_connected_providers_returns_failure_step(
        self, agent, mock_credential_resolver
    ):
        """Sin proveedores conectados, registra un paso de fallo."""
        with patch("app.agents.multi_provider_agent.registry") as mock_registry:
            mock_registry.get_connected_email_providers.return_value = []

            result = agent.execute("list_emails", {})

        assert len(result.steps) == 1
        assert result.steps[0]["success"] is False
        assert "No hay proveedores" in result.steps[0]["result"]
