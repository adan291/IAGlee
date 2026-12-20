"""Tests de propiedades para la validación de configuración."""

# Feature: workspace-hardening, Property 1: Validación de variables críticas según provider

import pytest
from hypothesis import given, settings, strategies as st

from app.config import ConfigurationError, validate_config
import app.config as cfg


# Estrategia: valor presente (no vacío) o ausente (vacío/None)
def var_value() -> st.SearchStrategy[str | None]:
    """Genera un valor presente (cadena no vacía) o ausente (vacío o None)."""
    return st.one_of(
        st.just(None),
        st.just(""),
        st.text(min_size=1, max_size=50).filter(lambda s: s.strip() != ""),
    )


def is_present(val: str | None) -> bool:
    """Retorna True si el valor es considerado presente (no vacío, no None)."""
    return bool(val)


# Estrategia: AI_PROVIDER es "gemini", "ollama", u otro valor arbitrario
ai_provider_strategy = st.one_of(
    st.just("gemini"),
    st.just("ollama"),
    st.text(min_size=1, max_size=20).filter(lambda s: s not in ("gemini", "ollama")),
)


@settings(max_examples=150)
@given(
    client_id=var_value(),
    client_secret=var_value(),
    gemini_key=var_value(),
    provider=ai_provider_strategy,
)
def test_validate_config_raises_iff_critical_var_missing(
    client_id: str | None,
    client_secret: str | None,
    gemini_key: str | None,
    provider: str,
) -> None:
    """Validates: Requirements 1.1, 1.2, 1.3, 1.5

    Para cualquier estado de configuración de variables de entorno y cualquier
    valor de AI_PROVIDER, validate_config() debe lanzar ConfigurationError si y
    solo si alguna variable crítica está ausente o vacía.

    Variables críticas:
    - GOOGLE_CLIENT_ID y GOOGLE_CLIENT_SECRET siempre
    - GEMINI_API_KEY solo cuando AI_PROVIDER == "gemini"

    Cuando AI_PROVIDER es "ollama", la ausencia de GEMINI_API_KEY no debe
    generar error.
    """
    # Guardar originales
    orig = (cfg.GOOGLE_CLIENT_ID, cfg.GOOGLE_CLIENT_SECRET, cfg.GEMINI_API_KEY, cfg.AI_PROVIDER)

    try:
        # Configurar estado
        cfg.GOOGLE_CLIENT_ID = client_id
        cfg.GOOGLE_CLIENT_SECRET = client_secret
        cfg.GEMINI_API_KEY = gemini_key
        cfg.AI_PROVIDER = provider

        # Calcular las variables críticas faltantes esperadas
        expected_missing: list[str] = []
        if not is_present(client_id):
            expected_missing.append("GOOGLE_CLIENT_ID")
        if not is_present(client_secret):
            expected_missing.append("GOOGLE_CLIENT_SECRET")
        if provider == "gemini" and not is_present(gemini_key):
            expected_missing.append("GEMINI_API_KEY")

        should_raise = len(expected_missing) > 0

        if should_raise:
            with pytest.raises(ConfigurationError) as exc_info:
                validate_config()
            # Verificar que las variables faltantes reportadas coinciden
            assert set(exc_info.value.missing_vars) == set(expected_missing)
        else:
            # No debe lanzar excepción
            validate_config()

    finally:
        # Restaurar originales
        cfg.GOOGLE_CLIENT_ID, cfg.GOOGLE_CLIENT_SECRET, cfg.GEMINI_API_KEY, cfg.AI_PROVIDER = orig


# Feature: workspace-hardening, Property 2: Mensaje de error identifica todas las variables faltantes

# Todas las variables que pueden ser críticas (GEMINI_API_KEY es crítica cuando provider == "gemini")
ALL_CRITICAL_VARS = ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GEMINI_API_KEY"]

# Estrategia: subconjuntos no vacíos de variables críticas
non_empty_subsets = st.lists(
    st.sampled_from(ALL_CRITICAL_VARS), min_size=1, max_size=3, unique=True
)


@settings(max_examples=150)
@given(missing_subset=non_empty_subsets)
def test_error_message_contains_all_missing_variable_names(
    missing_subset: list[str],
) -> None:
    """Validates: Requirements 1.4

    Para cualquier subconjunto no vacío de variables críticas faltantes, el
    mensaje de la excepción ConfigurationError lanzada por validate_config()
    debe contener el nombre de cada variable faltante del subconjunto.
    """
    orig = (cfg.GOOGLE_CLIENT_ID, cfg.GOOGLE_CLIENT_SECRET, cfg.GEMINI_API_KEY, cfg.AI_PROVIDER)

    try:
        # Forzar provider a "gemini" para que GEMINI_API_KEY sea crítica
        cfg.AI_PROVIDER = "gemini"

        # Configurar: variables en missing_subset quedan vacías, las demás tienen valor
        for var in ALL_CRITICAL_VARS:
            if var in missing_subset:
                setattr(cfg, var, "")
            else:
                setattr(cfg, var, "valid-value")

        with pytest.raises(ConfigurationError) as exc_info:
            validate_config()

        error_message = str(exc_info.value)

        # Cada variable faltante debe aparecer en el mensaje de error
        for var_name in missing_subset:
            assert var_name in error_message, (
                f"Variable faltante '{var_name}' no aparece en el mensaje de error: {error_message}"
            )

    finally:
        cfg.GOOGLE_CLIENT_ID, cfg.GOOGLE_CLIENT_SECRET, cfg.GEMINI_API_KEY, cfg.AI_PROVIDER = orig
