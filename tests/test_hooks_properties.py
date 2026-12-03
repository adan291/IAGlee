"""Tests de propiedades para el hook de limpieza diaria."""

# Feature: workspace-hardening, Property 7: Hook ejecuta ambas tareas

import pytest
from unittest.mock import patch, MagicMock
from hypothesis import given, settings, strategies as st

from app.agents.base_agent import AgentResult


# Estrategia: credenciales mock aleatorias (diccionarios con datos variados)
credentials_strategy = st.fixed_dictionaries({
    "token": st.text(min_size=1, max_size=100),
    "refresh_token": st.text(min_size=1, max_size=100),
    "client_id": st.text(min_size=1, max_size=50),
    "client_secret": st.text(min_size=1, max_size=50),
})


def _make_agent_result(agent_name: str) -> AgentResult:
    """Crea un AgentResult simulado con status completado."""
    result = AgentResult(agent_name)
    result.finish("mock result")
    return result


@settings(max_examples=100)
@given(creds=credentials_strategy)
def test_daily_cleanup_invokes_both_newsletter_cleanup_and_duplicate_detection(
    creds: dict,
) -> None:
    """Validates: Requirements 4.3

    Para cualquier disparo del evento daily_cleanup con credenciales válidas,
    el Hook_Limpieza_Diaria debe invocar tanto la limpieza de newsletters como
    la detección de duplicados, retornando resultados de ambas operaciones.
    """
    mock_email_result = _make_agent_result("email_agent")
    mock_drive_result = _make_agent_result("drive_agent")

    mock_email_agent = MagicMock()
    mock_email_agent.execute.return_value = mock_email_result

    mock_drive_agent = MagicMock()
    mock_drive_agent.execute.return_value = mock_drive_result

    with patch("app.hooks.daily_cleanup.EmailAgent", return_value=mock_email_agent) as email_cls, \
         patch("app.hooks.daily_cleanup.DriveAgent", return_value=mock_drive_agent) as drive_cls, \
         patch("app.hooks.daily_cleanup.load_rules", return_value={}):

        from app.hooks.daily_cleanup import daily_cleanup

        result = daily_cleanup({"credentials": creds})

        # Verificar que ambos agentes fueron instanciados con las credenciales
        email_cls.assert_called_once_with(creds, {})
        drive_cls.assert_called_once_with(creds, {})

        # Verificar que se invocó clean_newsletters en el agente de email
        mock_email_agent.execute.assert_called_once_with("clean_newsletters", {"max": 20})

        # Verificar que se invocó find_duplicates en el agente de drive
        mock_drive_agent.execute.assert_called_once_with("find_duplicates")

        # Verificar que el resultado contiene ambas claves
        assert result["status"] == "ok"
        assert "email" in result["results"], "Resultado debe contener clave 'email'"
        assert "drive" in result["results"], "Resultado debe contener clave 'drive'"


# Feature: workspace-hardening, Property 8: Resiliencia de hooks ante fallos

# Estrategia: tipos de excepción y mensajes aleatorios
exception_types = st.sampled_from([
    ValueError, TypeError, RuntimeError, KeyError, IOError,
    AttributeError, IndexError, ZeroDivisionError, OverflowError,
    NotImplementedError, PermissionError, FileNotFoundError,
])

exception_message_strategy = st.text(min_size=0, max_size=200)

event_name_strategy = st.text(
    alphabet=st.characters(whitelist_categories=("L", "N"), whitelist_characters="_-"),
    min_size=1,
    max_size=50,
)

hook_name_strategy = st.text(
    alphabet=st.characters(whitelist_categories=("L", "N"), whitelist_characters="_-"),
    min_size=1,
    max_size=50,
)


@settings(max_examples=100)
@given(
    exc_type=exception_types,
    exc_msg=exception_message_strategy,
    event=event_name_strategy,
    hook_name=hook_name_strategy,
)
def test_hook_engine_resilience_on_hook_failure(
    exc_type: type,
    exc_msg: str,
    event: str,
    hook_name: str,
) -> None:
    """Validates: Requirements 4.4

    Para cualquier hook registrado que lance una excepción durante su ejecución,
    el HookEngine debe registrar el error en su log interno (con status 'error')
    y continuar operando sin propagar la excepción al caller.
    """
    from app.hooks.hook_engine import HookEngine

    engine = HookEngine()

    def failing_hook(data, **kwargs):
        raise exc_type(exc_msg)

    engine.register(event, hook_name, failing_hook)

    # trigger() must NOT propagate the exception
    results = engine.trigger(event, {"test": True})

    # The expected error string as captured by str(e) in the engine
    expected_error = str(exc_type(exc_msg))

    # Verify results contain an error entry
    assert len(results) == 1, "trigger() debe retornar exactamente un resultado"
    entry = results[0]
    assert entry["status"] == "error", "El status debe ser 'error' cuando el hook falla"
    assert entry["hook"] == hook_name, "El nombre del hook debe coincidir"
    assert entry["event"] == event, "El evento debe coincidir"
    assert entry["error"] == expected_error, (
        f"El error capturado debe coincidir con str(exception): "
        f"got {entry['error']!r}, expected {expected_error!r}"
    )

    # Verify the internal log also has the error entry
    log = engine.get_log()
    assert len(log) == 1, "El log interno debe tener exactamente una entrada"
    assert log[0]["status"] == "error", "La entrada del log debe tener status 'error'"
    assert log[0]["error"] == expected_error, (
        "El error en el log debe contener el mensaje de la excepción"
    )
