"""Tests unitarios para la validación de configuración al arranque."""

import importlib
import os
from unittest.mock import patch

import pytest

from app.config import ConfigurationError, validate_config


class TestConfigurationError:
    """Tests para la clase ConfigurationError."""

    def test_missing_vars_field(self) -> None:
        """Verifica que ConfigurationError almacena las variables faltantes."""
        err = ConfigurationError(["GOOGLE_CLIENT_ID", "GEMINI_API_KEY"])
        assert err.missing_vars == ["GOOGLE_CLIENT_ID", "GEMINI_API_KEY"]

    def test_message_contains_all_vars(self) -> None:
        """Verifica que el mensaje lista todas las variables faltantes."""
        err = ConfigurationError(["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"])
        msg = str(err)
        assert "GOOGLE_CLIENT_ID" in msg
        assert "GOOGLE_CLIENT_SECRET" in msg

    def test_single_missing_var(self) -> None:
        """Verifica el mensaje con una sola variable faltante."""
        err = ConfigurationError(["GEMINI_API_KEY"])
        assert err.missing_vars == ["GEMINI_API_KEY"]
        assert "GEMINI_API_KEY" in str(err)


class TestValidateConfig:
    """Tests para validate_config()."""

    @patch.dict(os.environ, {
        "GOOGLE_CLIENT_ID": "test-id",
        "GOOGLE_CLIENT_SECRET": "test-secret",
        "GEMINI_API_KEY": "test-key",
        "AI_PROVIDER": "gemini",
    })
    def test_all_vars_present_gemini(self) -> None:
        """No lanza error cuando todas las variables están presentes con gemini."""
        import app.config as cfg
        orig_id, orig_secret, orig_key, orig_provider = (
            cfg.GOOGLE_CLIENT_ID, cfg.GOOGLE_CLIENT_SECRET,
            cfg.GEMINI_API_KEY, cfg.AI_PROVIDER,
        )
        try:
            cfg.GOOGLE_CLIENT_ID = "test-id"
            cfg.GOOGLE_CLIENT_SECRET = "test-secret"
            cfg.GEMINI_API_KEY = "test-key"
            cfg.AI_PROVIDER = "gemini"
            validate_config()  # No debe lanzar
        finally:
            cfg.GOOGLE_CLIENT_ID = orig_id
            cfg.GOOGLE_CLIENT_SECRET = orig_secret
            cfg.GEMINI_API_KEY = orig_key
            cfg.AI_PROVIDER = orig_provider

    def test_all_vars_present_ollama(self) -> None:
        """No lanza error con ollama aunque falte GEMINI_API_KEY."""
        import app.config as cfg
        orig_id, orig_secret, orig_key, orig_provider = (
            cfg.GOOGLE_CLIENT_ID, cfg.GOOGLE_CLIENT_SECRET,
            cfg.GEMINI_API_KEY, cfg.AI_PROVIDER,
        )
        try:
            cfg.GOOGLE_CLIENT_ID = "test-id"
            cfg.GOOGLE_CLIENT_SECRET = "test-secret"
            cfg.GEMINI_API_KEY = ""
            cfg.AI_PROVIDER = "ollama"
            validate_config()  # No debe lanzar
        finally:
            cfg.GOOGLE_CLIENT_ID = orig_id
            cfg.GOOGLE_CLIENT_SECRET = orig_secret
            cfg.GEMINI_API_KEY = orig_key
            cfg.AI_PROVIDER = orig_provider

    def test_missing_client_id(self) -> None:
        """Lanza ConfigurationError cuando falta GOOGLE_CLIENT_ID."""
        import app.config as cfg
        orig = cfg.GOOGLE_CLIENT_ID
        try:
            cfg.GOOGLE_CLIENT_ID = ""
            cfg.GOOGLE_CLIENT_SECRET = "test-secret"
            cfg.GEMINI_API_KEY = "test-key"
            cfg.AI_PROVIDER = "gemini"
            with pytest.raises(ConfigurationError) as exc_info:
                validate_config()
            assert "GOOGLE_CLIENT_ID" in exc_info.value.missing_vars
        finally:
            cfg.GOOGLE_CLIENT_ID = orig

    def test_missing_client_secret(self) -> None:
        """Lanza ConfigurationError cuando falta GOOGLE_CLIENT_SECRET."""
        import app.config as cfg
        orig = cfg.GOOGLE_CLIENT_SECRET
        try:
            cfg.GOOGLE_CLIENT_ID = "test-id"
            cfg.GOOGLE_CLIENT_SECRET = ""
            cfg.GEMINI_API_KEY = "test-key"
            cfg.AI_PROVIDER = "gemini"
            with pytest.raises(ConfigurationError) as exc_info:
                validate_config()
            assert "GOOGLE_CLIENT_SECRET" in exc_info.value.missing_vars
        finally:
            cfg.GOOGLE_CLIENT_SECRET = orig

    def test_missing_gemini_key_with_gemini_provider(self) -> None:
        """Lanza ConfigurationError cuando falta GEMINI_API_KEY con provider gemini."""
        import app.config as cfg
        orig_key, orig_provider = cfg.GEMINI_API_KEY, cfg.AI_PROVIDER
        try:
            cfg.GOOGLE_CLIENT_ID = "test-id"
            cfg.GOOGLE_CLIENT_SECRET = "test-secret"
            cfg.GEMINI_API_KEY = ""
            cfg.AI_PROVIDER = "gemini"
            with pytest.raises(ConfigurationError) as exc_info:
                validate_config()
            assert "GEMINI_API_KEY" in exc_info.value.missing_vars
        finally:
            cfg.GEMINI_API_KEY = orig_key
            cfg.AI_PROVIDER = orig_provider

    def test_missing_gemini_key_with_ollama_no_error(self) -> None:
        """No lanza error cuando falta GEMINI_API_KEY con provider ollama."""
        import app.config as cfg
        orig_key, orig_provider = cfg.GEMINI_API_KEY, cfg.AI_PROVIDER
        try:
            cfg.GOOGLE_CLIENT_ID = "test-id"
            cfg.GOOGLE_CLIENT_SECRET = "test-secret"
            cfg.GEMINI_API_KEY = None
            cfg.AI_PROVIDER = "ollama"
            validate_config()  # No debe lanzar
        finally:
            cfg.GEMINI_API_KEY = orig_key
            cfg.AI_PROVIDER = orig_provider

    def test_multiple_missing_vars(self) -> None:
        """Reporta todas las variables faltantes, no solo la primera."""
        import app.config as cfg
        orig_id, orig_secret, orig_key = (
            cfg.GOOGLE_CLIENT_ID, cfg.GOOGLE_CLIENT_SECRET, cfg.GEMINI_API_KEY,
        )
        try:
            cfg.GOOGLE_CLIENT_ID = ""
            cfg.GOOGLE_CLIENT_SECRET = ""
            cfg.GEMINI_API_KEY = ""
            cfg.AI_PROVIDER = "gemini"
            with pytest.raises(ConfigurationError) as exc_info:
                validate_config()
            missing = exc_info.value.missing_vars
            assert "GOOGLE_CLIENT_ID" in missing
            assert "GOOGLE_CLIENT_SECRET" in missing
            assert "GEMINI_API_KEY" in missing
        finally:
            cfg.GOOGLE_CLIENT_ID = orig_id
            cfg.GOOGLE_CLIENT_SECRET = orig_secret
            cfg.GEMINI_API_KEY = orig_key
