"""Tests para el caché de correos con namespace por proveedor."""
import time
from unittest.mock import patch

import pytest

from app.cache import (
    _build_email_cache_key,
    cache_emails,
    get_cached_emails,
    init_db,
    invalidate_email_cache,
    invalidate_provider_email_cache,
    EMAIL_CACHE_TTL,
)


@pytest.fixture(autouse=True)
def setup_db(tmp_path, monkeypatch):
    """Configura una base de datos temporal para cada test."""
    db_path = tmp_path / "test_cache.db"
    monkeypatch.setattr("app.cache.DB_PATH", db_path)
    init_db()
    yield


class TestBuildEmailCacheKey:
    """Tests para la función _build_email_cache_key."""

    def test_builds_key_with_all_parts(self):
        key = _build_email_cache_key("google", "inbox", 20, "token123")
        assert key == "google:emails:inbox:20:token123"

    def test_builds_key_with_empty_query(self):
        key = _build_email_cache_key("microsoft", "", 50, "")
        assert key == "microsoft:emails::50:"

    def test_different_providers_produce_different_keys(self):
        key_google = _build_email_cache_key("google", "test", 10, "")
        key_ms = _build_email_cache_key("microsoft", "test", 10, "")
        assert key_google != key_ms


class TestCacheEmailsWithProvider:
    """Tests para cache_emails con namespace de proveedor."""

    def test_cache_with_default_provider(self):
        emails = [{"id": "1", "subject": "Test"}]
        cache_emails("emails:inbox:20:", emails)
        result = get_cached_emails("emails:inbox:20:")
        assert result == emails

    def test_cache_with_explicit_provider(self):
        emails = [{"id": "2", "subject": "MS Email"}]
        cache_emails("emails:inbox:20:", emails, provider_id="microsoft")
        result = get_cached_emails("emails:inbox:20:", provider_id="microsoft")
        assert result == emails

    def test_different_providers_have_isolated_caches(self):
        google_emails = [{"id": "g1", "subject": "Google Email"}]
        ms_emails = [{"id": "m1", "subject": "Microsoft Email"}]

        cache_emails("emails:inbox:20:", google_emails, provider_id="google")
        cache_emails("emails:inbox:20:", ms_emails, provider_id="microsoft")

        result_google = get_cached_emails("emails:inbox:20:", provider_id="google")
        result_ms = get_cached_emails("emails:inbox:20:", provider_id="microsoft")

        assert result_google == google_emails
        assert result_ms == ms_emails

    def test_cache_with_already_namespaced_key(self):
        """Si la clave ya tiene el prefijo del proveedor, no se duplica."""
        emails = [{"id": "1", "subject": "Test"}]
        cache_emails("google:emails:inbox:20:", emails, provider_id="google")
        result = get_cached_emails("google:emails:inbox:20:", provider_id="google")
        assert result == emails

    def test_expired_cache_returns_none(self):
        emails = [{"id": "1", "subject": "Test"}]
        cache_emails("emails:inbox:20:", emails, provider_id="google")

        with patch("app.cache.time.time", return_value=time.time() + EMAIL_CACHE_TTL + 1):
            result = get_cached_emails("emails:inbox:20:", provider_id="google")
        assert result is None


class TestInvalidateProviderEmailCache:
    """Tests para invalidate_provider_email_cache."""

    def test_invalidates_only_specified_provider(self):
        google_emails = [{"id": "g1", "subject": "Google"}]
        ms_emails = [{"id": "m1", "subject": "Microsoft"}]

        cache_emails("emails:inbox:20:", google_emails, provider_id="google")
        cache_emails("emails:inbox:20:", ms_emails, provider_id="microsoft")

        invalidate_provider_email_cache("google")

        assert get_cached_emails("emails:inbox:20:", provider_id="google") is None
        assert get_cached_emails("emails:inbox:20:", provider_id="microsoft") == ms_emails

    def test_invalidates_all_keys_for_provider(self):
        emails1 = [{"id": "1"}]
        emails2 = [{"id": "2"}]

        cache_emails("emails:inbox:20:", emails1, provider_id="google")
        cache_emails("emails:starred:10:", emails2, provider_id="google")

        invalidate_provider_email_cache("google")

        assert get_cached_emails("emails:inbox:20:", provider_id="google") is None
        assert get_cached_emails("emails:starred:10:", provider_id="google") is None

    def test_invalidate_nonexistent_provider_does_not_error(self):
        """Invalidar un proveedor sin caché no lanza error."""
        invalidate_provider_email_cache("nonexistent")


class TestInvalidateAllEmailCache:
    """Tests para invalidate_email_cache (limpia todo)."""

    def test_clears_all_providers(self):
        cache_emails("emails:inbox:20:", [{"id": "g1"}], provider_id="google")
        cache_emails("emails:inbox:20:", [{"id": "m1"}], provider_id="microsoft")

        invalidate_email_cache()

        assert get_cached_emails("emails:inbox:20:", provider_id="google") is None
        assert get_cached_emails("emails:inbox:20:", provider_id="microsoft") is None
