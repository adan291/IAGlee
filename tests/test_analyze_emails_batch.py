"""Tests para analyze_emails_batch en ai_engine.py."""

import json
from unittest.mock import patch

import pytest

from app.ai_engine import analyze_emails_batch, RateLimitError


SAMPLE_EMAILS = [
    {"id": "msg1", "from": "promo@tienda.com", "subject": "Oferta 50%", "snippet": "Gran descuento"},
    {"id": "msg2", "from": "jefe@trabajo.com", "subject": "Reunión", "snippet": "Mañana a las 10"},
]

SAMPLE_TEMPLATE = "Analiza estos correos:\n{emails_json}"


class TestAnalyzeEmailsBatchListResponse:
    """Cuando _ask_ai retorna una lista, se devuelve directamente."""

    def test_returns_list_response_directly(self):
        ai_response = [
            {"id": "msg1", "action": "archive", "reason": "promo"},
            {"id": "msg2", "action": "keep", "reason": "trabajo"},
        ]
        with patch("app.ai_engine._ask_ai", return_value=ai_response):
            result = analyze_emails_batch(SAMPLE_EMAILS, SAMPLE_TEMPLATE)
        assert result == ai_response


class TestAnalyzeEmailsBatchDictResponse:
    """Cuando _ask_ai retorna un dict, se extrae la lista de claves conocidas."""

    @pytest.mark.parametrize("key", ["items", "emails", "results", "data"])
    def test_extracts_list_from_known_dict_keys(self, key):
        inner = [{"id": "msg1", "action": "archive", "reason": "promo"}]
        with patch("app.ai_engine._ask_ai", return_value={key: inner}):
            result = analyze_emails_batch(SAMPLE_EMAILS, SAMPLE_TEMPLATE)
        assert result == inner

    def test_returns_empty_for_dict_without_known_keys(self):
        with patch("app.ai_engine._ask_ai", return_value={"unknown": "value"}):
            result = analyze_emails_batch(SAMPLE_EMAILS, SAMPLE_TEMPLATE)
        assert result == []


class TestAnalyzeEmailsBatchErrorHandling:
    """Manejo de errores: JSON inválido, excepciones, rate limit."""

    def test_returns_empty_on_unexpected_response_type(self):
        with patch("app.ai_engine._ask_ai", return_value="not json list"):
            result = analyze_emails_batch(SAMPLE_EMAILS, SAMPLE_TEMPLATE)
        assert result == []

    def test_returns_empty_on_exception(self):
        with patch("app.ai_engine._ask_ai", side_effect=ValueError("parse error")):
            result = analyze_emails_batch(SAMPLE_EMAILS, SAMPLE_TEMPLATE)
        assert result == []

    def test_reraises_rate_limit_error(self):
        with patch("app.ai_engine._ask_ai", side_effect=RateLimitError("limit")):
            with pytest.raises(RateLimitError):
                analyze_emails_batch(SAMPLE_EMAILS, SAMPLE_TEMPLATE)


class TestAnalyzeEmailsBatchPromptFormatting:
    """Verifica que el prompt se formatea correctamente con emails y kwargs."""

    def test_formats_prompt_with_emails_json(self):
        captured = {}

        def mock_ask_ai(prompt):
            captured["prompt"] = prompt
            return []

        with patch("app.ai_engine._ask_ai", side_effect=mock_ask_ai):
            analyze_emails_batch(SAMPLE_EMAILS, SAMPLE_TEMPLATE)

        assert json.dumps(SAMPLE_EMAILS, ensure_ascii=False) in captured["prompt"]

    def test_formats_prompt_with_kwargs(self):
        template = "User wants: {user_prompt}\nEmails: {emails_json}"
        captured = {}

        def mock_ask_ai(prompt):
            captured["prompt"] = prompt
            return []

        with patch("app.ai_engine._ask_ai", side_effect=mock_ask_ai):
            analyze_emails_batch(SAMPLE_EMAILS, template, user_prompt="find spam")

        assert "find spam" in captured["prompt"]
