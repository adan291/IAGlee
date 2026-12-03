"""Tests unitarios para generate_clean_plan, generate_label_plan, generate_organize_plan.

Valida: Requisitos 1.1, 2.1, 2.4, 3.1, 1.5, 6.1
"""

from unittest.mock import patch, MagicMock

import pytest

from app.ai_engine import RateLimitError
from app.quick_actions import (
    generate_clean_plan,
    generate_label_plan,
    generate_organize_plan,
    generate_custom_plan,
    _extract_items_list,
    VALID_ACTIONS,
)

# Los routers importan get_creds directamente; sin esto los tests usarían los tokens reales
pytestmark = pytest.mark.usefixtures("patch_router_creds")


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

FAKE_EMAILS = [
    {"id": "msg1", "from": "promo@tienda.com", "subject": "Oferta 50%", "date": "2024-01-01", "snippet": "Gran oferta", "labels": []},
    {"id": "msg2", "from": "boss@work.com", "subject": "Reunión lunes", "date": "2024-01-02", "snippet": "Reunión importante", "labels": []},
    {"id": "msg3", "from": "spam@junk.com", "subject": "Ganaste un premio", "date": "2024-01-03", "snippet": "Haz clic aquí", "labels": []},
]

FAKE_LIST_RESULT = {"emails": FAKE_EMAILS, "nextPageToken": None, "totalEstimate": 3}


def _ai_response_clean(prompt: str):
    return [
        {"id": "msg1", "action": "archive", "reason": "promoción antigua"},
        {"id": "msg2", "action": "keep", "reason": "correo de trabajo"},
        {"id": "msg3", "action": "delete", "reason": "spam evidente"},
    ]


def _ai_response_label(prompt: str):
    return [
        {"id": "msg1", "action": "label", "label": "Compras", "reason": "correo de tienda"},
        {"id": "msg2", "action": "label", "label": "Trabajo", "reason": "correo laboral"},
        {"id": "msg3", "action": "label", "label": "Spam", "reason": "correo basura"},
    ]


def _ai_response_organize(prompt: str):
    return [
        {"id": "msg1", "action": "archive", "reason": "promoción antigua"},
        {"id": "msg2", "action": "label", "label": "Trabajo", "reason": "correo laboral"},
        {"id": "msg3", "action": "delete", "reason": "spam"},
    ]


# ---------------------------------------------------------------------------
# Tests para _extract_items_list
# ---------------------------------------------------------------------------

class TestExtractItemsList:
    """Tests para la función auxiliar _extract_items_list."""

    def test_returns_list_directly(self):
        items = [{"id": "1"}, {"id": "2"}]
        assert _extract_items_list(items) == items

    def test_extracts_from_dict_items_key(self):
        response = {"items": [{"id": "1"}], "meta": "info"}
        assert _extract_items_list(response) == [{"id": "1"}]

    def test_extracts_from_dict_emails_key(self):
        response = {"emails": [{"id": "1"}]}
        assert _extract_items_list(response) == [{"id": "1"}]

    def test_extracts_from_dict_unknown_key(self):
        response = {"unknown_key": [{"id": "1"}]}
        assert _extract_items_list(response) == [{"id": "1"}]

    def test_returns_empty_for_non_list_non_dict(self):
        assert _extract_items_list("string") == []
        assert _extract_items_list(42) == []
        assert _extract_items_list(None) == []

    def test_returns_empty_for_dict_without_lists(self):
        assert _extract_items_list({"key": "value"}) == []


# ---------------------------------------------------------------------------
# Tests para generate_clean_plan
# ---------------------------------------------------------------------------

class TestGenerateCleanPlan:
    """Tests para generate_clean_plan."""

    @patch("app.quick_actions._ask_ai", side_effect=_ai_response_clean)
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_generates_valid_clean_plan(self, mock_list, mock_ai):
        creds = MagicMock()
        plan = generate_clean_plan(creds, max_emails=20)

        assert plan.action_type == "clean"
        assert len(plan.items) == 3
        assert plan.summary["total"] == 3
        assert plan.summary["to_archive"] == 1
        assert plan.summary["to_delete"] == 1
        assert plan.summary["to_keep"] == 1
        for item in plan.items:
            assert item["action"] in VALID_ACTIONS

    @patch("app.quick_actions._ask_ai", side_effect=_ai_response_clean)
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_calls_list_emails_with_credentials(self, mock_list, mock_ai):
        creds = MagicMock()
        generate_clean_plan(creds, max_emails=10)
        mock_list.assert_called_once_with(creds, max_results=10)

    @patch("app.quick_actions._ask_ai", side_effect=RateLimitError("rate limited"))
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_reraises_rate_limit_error(self, mock_list, mock_ai):
        creds = MagicMock()
        with pytest.raises(RateLimitError):
            generate_clean_plan(creds)

    @patch("app.quick_actions._ask_ai", side_effect=ConnectionError("no AI"))
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_reraises_connection_error(self, mock_list, mock_ai):
        creds = MagicMock()
        with pytest.raises(ConnectionError):
            generate_clean_plan(creds)

    @patch("app.quick_actions._ask_ai", side_effect=RuntimeError("AI unavailable"))
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_reraises_runtime_error(self, mock_list, mock_ai):
        creds = MagicMock()
        with pytest.raises(RuntimeError, match="AI unavailable"):
            generate_clean_plan(creds)

    @patch("app.quick_actions._ask_ai", side_effect=ValueError("unexpected"))
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_wraps_unexpected_error_in_runtime_error(self, mock_list, mock_ai):
        creds = MagicMock()
        with pytest.raises(RuntimeError, match="Error al generar plan de limpieza"):
            generate_clean_plan(creds)

    @patch("app.quick_actions._ask_ai", return_value=[])
    @patch("app.quick_actions.list_emails", return_value={"emails": [], "nextPageToken": None, "totalEstimate": 0})
    def test_empty_inbox_returns_empty_plan(self, mock_list, mock_ai):
        creds = MagicMock()
        plan = generate_clean_plan(creds)
        assert plan.action_type == "clean"
        assert plan.items == []
        assert plan.summary["total"] == 0


# ---------------------------------------------------------------------------
# Tests para generate_label_plan
# ---------------------------------------------------------------------------

class TestGenerateLabelPlan:
    """Tests para generate_label_plan."""

    @patch("app.quick_actions._ask_ai", side_effect=_ai_response_label)
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_generates_valid_label_plan(self, mock_list, mock_ai):
        creds = MagicMock()
        plan = generate_label_plan(creds, max_emails=20)

        assert plan.action_type == "auto_label"
        assert len(plan.items) == 3
        assert plan.summary["to_label"] == 3
        for item in plan.items:
            assert item["action"] == "label"
            assert "label" in item

    @patch("app.quick_actions._ask_ai", side_effect=RateLimitError("rate limited"))
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_reraises_rate_limit_error(self, mock_list, mock_ai):
        creds = MagicMock()
        with pytest.raises(RateLimitError):
            generate_label_plan(creds)

    @patch("app.quick_actions._ask_ai", side_effect=ConnectionError("no AI"))
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_reraises_connection_error(self, mock_list, mock_ai):
        creds = MagicMock()
        with pytest.raises(ConnectionError):
            generate_label_plan(creds)

    @patch("app.quick_actions._ask_ai", side_effect=ValueError("unexpected"))
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_wraps_unexpected_error_in_runtime_error(self, mock_list, mock_ai):
        creds = MagicMock()
        with pytest.raises(RuntimeError, match="Error al generar plan de etiquetado"):
            generate_label_plan(creds)


# ---------------------------------------------------------------------------
# Tests para generate_organize_plan
# ---------------------------------------------------------------------------

class TestGenerateOrganizePlan:
    """Tests para generate_organize_plan."""

    @patch("app.quick_actions._ask_ai", side_effect=_ai_response_organize)
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_generates_valid_organize_plan(self, mock_list, mock_ai):
        creds = MagicMock()
        plan = generate_organize_plan(creds, max_emails=20)

        assert plan.action_type == "organize"
        assert len(plan.items) == 3
        assert plan.summary["total"] == 3
        assert plan.summary["to_archive"] == 1
        assert plan.summary["to_delete"] == 1
        assert plan.summary["to_label"] == 1

    @patch("app.quick_actions._ask_ai", side_effect=RateLimitError("rate limited"))
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_reraises_rate_limit_error(self, mock_list, mock_ai):
        creds = MagicMock()
        with pytest.raises(RateLimitError):
            generate_organize_plan(creds)

    @patch("app.quick_actions._ask_ai", side_effect=ConnectionError("no AI"))
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_reraises_connection_error(self, mock_list, mock_ai):
        creds = MagicMock()
        with pytest.raises(ConnectionError):
            generate_organize_plan(creds)

    @patch("app.quick_actions._ask_ai", side_effect=ValueError("unexpected"))
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_wraps_unexpected_error_in_runtime_error(self, mock_list, mock_ai):
        creds = MagicMock()
        with pytest.raises(RuntimeError, match="Error al generar plan de organización"):
            generate_organize_plan(creds)

    @patch("app.quick_actions._ask_ai", return_value={"items": [{"id": "msg1", "action": "archive", "reason": "promo"}]})
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_handles_dict_response_with_items_key(self, mock_list, mock_ai):
        """Verifica que se extrae la lista cuando la IA retorna un dict con clave 'items'."""
        creds = MagicMock()
        plan = generate_organize_plan(creds)
        assert len(plan.items) == 1
        assert plan.items[0]["id"] == "msg1"


# ---------------------------------------------------------------------------
# Helpers para generate_custom_plan
# ---------------------------------------------------------------------------

def _ai_response_custom_label(prompt: str):
    return [
        {"id": "msg1", "action": "label", "label": "Compras", "reason": "correo de tienda"},
        {"id": "msg2", "action": "label", "label": "Trabajo", "reason": "correo laboral"},
    ]


def _ai_response_custom_archive(prompt: str):
    return [
        {"id": "msg1", "action": "archive", "reason": "promoción antigua"},
        {"id": "msg3", "action": "archive", "reason": "spam"},
    ]


# ---------------------------------------------------------------------------
# Tests para generate_custom_plan
# ---------------------------------------------------------------------------

class TestGenerateCustomPlan:
    """Tests para generate_custom_plan. Valida: Requisitos 4.3, 4.6"""

    @patch("app.quick_actions._ask_ai", side_effect=_ai_response_custom_label)
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_generates_valid_custom_plan_label(self, mock_list, mock_ai):
        creds = MagicMock()
        plan = generate_custom_plan(creds, prompt="Etiqueta correos de tiendas como Compras", action_type="label")

        assert plan.action_type == "custom"
        assert len(plan.items) == 2
        assert plan.summary["total"] == 2
        assert plan.summary["to_label"] == 2
        for item in plan.items:
            assert item["action"] in VALID_ACTIONS
            assert item.get("reason")

    @patch("app.quick_actions._ask_ai", side_effect=_ai_response_custom_archive)
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_generates_valid_custom_plan_archive(self, mock_list, mock_ai):
        creds = MagicMock()
        plan = generate_custom_plan(creds, prompt="Archiva correos promocionales", action_type="archive")

        assert plan.action_type == "custom"
        assert len(plan.items) == 2
        assert plan.summary["to_archive"] == 2

    @patch("app.quick_actions._ask_ai", side_effect=_ai_response_custom_label)
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_calls_list_emails_with_max_emails(self, mock_list, mock_ai):
        creds = MagicMock()
        generate_custom_plan(creds, prompt="Etiqueta correos", action_type="label", max_emails=10)
        mock_list.assert_called_once_with(creds, max_results=10)

    @patch("app.quick_actions._ask_ai", side_effect=_ai_response_custom_label)
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_formats_prompt_with_user_input(self, mock_list, mock_ai):
        """Verifica que el prompt enviado a la IA contiene el prompt del usuario y el action_type."""
        creds = MagicMock()
        generate_custom_plan(creds, prompt="Encuentra correos de Amazon", action_type="label")
        sent_prompt = mock_ai.call_args[0][0]
        assert "Encuentra correos de Amazon" in sent_prompt
        assert "label" in sent_prompt

    @patch("app.quick_actions._ask_ai", side_effect=RateLimitError("rate limited"))
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_reraises_rate_limit_error(self, mock_list, mock_ai):
        creds = MagicMock()
        with pytest.raises(RateLimitError):
            generate_custom_plan(creds, prompt="test prompt largo suficiente", action_type="label")

    @patch("app.quick_actions._ask_ai", side_effect=ConnectionError("no AI"))
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_reraises_connection_error(self, mock_list, mock_ai):
        creds = MagicMock()
        with pytest.raises(ConnectionError):
            generate_custom_plan(creds, prompt="test prompt largo suficiente", action_type="label")

    @patch("app.quick_actions._ask_ai", side_effect=RuntimeError("AI unavailable"))
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_reraises_runtime_error(self, mock_list, mock_ai):
        creds = MagicMock()
        with pytest.raises(RuntimeError, match="AI unavailable"):
            generate_custom_plan(creds, prompt="test prompt largo suficiente", action_type="label")

    @patch("app.quick_actions._ask_ai", side_effect=ValueError("unexpected"))
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_wraps_unexpected_error_in_runtime_error(self, mock_list, mock_ai):
        creds = MagicMock()
        with pytest.raises(RuntimeError, match="Error al generar plan personalizado"):
            generate_custom_plan(creds, prompt="test prompt largo suficiente", action_type="label")

    @patch("app.quick_actions._ask_ai", return_value=[])
    @patch("app.quick_actions.list_emails", return_value={"emails": [], "nextPageToken": None, "totalEstimate": 0})
    def test_empty_inbox_returns_empty_plan(self, mock_list, mock_ai):
        creds = MagicMock()
        plan = generate_custom_plan(creds, prompt="Etiqueta todo", action_type="label")
        assert plan.action_type == "custom"
        assert plan.items == []
        assert plan.summary["total"] == 0

    @patch("app.quick_actions._ask_ai", return_value=[
        {"id": "msg1", "action": "label", "label": "Compras", "reason": "tienda"},
        {"id": "bad_id", "action": "label", "label": "X", "reason": "no existe"},
        {"id": "msg2", "action": "invalid_action", "reason": "acción inválida"},
        {"id": "msg3", "action": "archive"},  # sin reason
    ])
    @patch("app.quick_actions.list_emails", return_value=FAKE_LIST_RESULT)
    def test_filters_malformed_items_from_ai_response(self, mock_list, mock_ai):
        """Verifica que items con id inválido, acción inválida o sin reason se omiten (Req 4.6)."""
        creds = MagicMock()
        plan = generate_custom_plan(creds, prompt="Etiqueta correos de tiendas", action_type="label")
        assert len(plan.items) == 1
        assert plan.items[0]["id"] == "msg1"


from app.quick_actions import execute_plan, QuickActionPlan, QuickActionResult
from app.gmail_service import GmailServiceError


# ---------------------------------------------------------------------------
# Tests para execute_plan
# ---------------------------------------------------------------------------

def _make_plan(items: list[dict], action_type: str = "clean") -> QuickActionPlan:
    """Helper para crear un QuickActionPlan de prueba."""
    summary = {
        "total": len(items),
        "to_archive": sum(1 for i in items if i.get("action") == "archive"),
        "to_delete": sum(1 for i in items if i.get("action") == "delete"),
        "to_label": sum(1 for i in items if i.get("action") == "label"),
        "to_keep": sum(1 for i in items if i.get("action") == "keep"),
    }
    return QuickActionPlan(action_type=action_type, items=items, summary=summary)


class TestExecutePlan:
    """Tests para execute_plan. Valida: Requisitos 1.3, 2.3, 2.5, 3.3, 3.6, 6.2"""

    @patch("app.quick_actions.archive_email")
    @patch("app.quick_actions.delete_email")
    def test_executes_archive_and_delete(self, mock_delete, mock_archive):
        creds = MagicMock()
        items = [
            {"id": "msg1", "subject": "Promo", "action": "archive", "reason": "promo"},
            {"id": "msg2", "subject": "Spam", "action": "delete", "reason": "spam"},
        ]
        plan = _make_plan(items)
        result = execute_plan(creds, plan)

        mock_archive.assert_called_once_with(creds, "msg1")
        mock_delete.assert_called_once_with(creds, "msg2")
        assert result.succeeded == 2
        assert result.failed == 0
        assert result.skipped == 0
        assert result.processed == 2

    @patch("app.quick_actions.apply_label")
    @patch("app.quick_actions.get_or_create_label", return_value="label_123")
    def test_executes_label_action(self, mock_get_label, mock_apply):
        creds = MagicMock()
        items = [
            {"id": "msg1", "subject": "Factura", "action": "label", "label": "Facturas", "reason": "factura"},
        ]
        plan = _make_plan(items)
        result = execute_plan(creds, plan)

        mock_get_label.assert_called_once_with(creds, "Facturas")
        mock_apply.assert_called_once_with(creds, "msg1", "label_123")
        assert result.succeeded == 1

    def test_keep_action_succeeds_without_api_call(self):
        creds = MagicMock()
        items = [
            {"id": "msg1", "subject": "Importante", "action": "keep", "reason": "importante"},
        ]
        plan = _make_plan(items)
        result = execute_plan(creds, plan)

        assert result.succeeded == 1
        assert result.processed == 1
        assert result.details[0]["success"] is True

    @patch("app.quick_actions.archive_email")
    def test_excluded_ids_are_skipped(self, mock_archive):
        creds = MagicMock()
        items = [
            {"id": "msg1", "subject": "Promo", "action": "archive", "reason": "promo"},
            {"id": "msg2", "subject": "Otro", "action": "archive", "reason": "otro"},
        ]
        plan = _make_plan(items)
        result = execute_plan(creds, plan, excluded_ids=["msg1"])

        mock_archive.assert_called_once_with(creds, "msg2")
        assert result.skipped == 1
        assert result.succeeded == 1
        assert result.processed == 2
        assert result.details[0]["error"] == "excluded"

    @patch("app.quick_actions.archive_email", side_effect=GmailServiceError("archive", "msg1", Exception("fail"), status_code=500))
    def test_partial_failure_records_error(self, mock_archive):
        creds = MagicMock()
        items = [
            {"id": "msg1", "subject": "Promo", "action": "archive", "reason": "promo"},
        ]
        plan = _make_plan(items)
        result = execute_plan(creds, plan)

        assert result.failed == 1
        assert result.succeeded == 0
        assert result.details[0]["success"] is False
        assert result.details[0]["error"] is not None

    @patch("app.quick_actions.archive_email")
    def test_rate_limit_marks_remaining_as_skipped(self, mock_archive):
        rate_err = GmailServiceError("archive", "msg1", Exception("rate"), status_code=429)
        mock_archive.side_effect = [rate_err]
        creds = MagicMock()
        items = [
            {"id": "msg1", "subject": "Promo1", "action": "archive", "reason": "promo"},
            {"id": "msg2", "subject": "Promo2", "action": "archive", "reason": "promo"},
            {"id": "msg3", "subject": "Promo3", "action": "archive", "reason": "promo"},
        ]
        plan = _make_plan(items)
        result = execute_plan(creds, plan)

        assert result.skipped == 3  # msg1 rate_limited + msg2, msg3 skipped
        assert result.succeeded == 0
        assert result.failed == 0
        assert result.processed == 3
        assert result.details[0]["error"] == "rate_limited"
        assert result.details[1]["error"] == "rate_limited"
        assert result.details[2]["error"] == "rate_limited"

    def test_counters_are_consistent(self):
        creds = MagicMock()
        items = [
            {"id": "msg1", "subject": "A", "action": "keep", "reason": "ok"},
        ]
        plan = _make_plan(items)
        result = execute_plan(creds, plan)

        assert result.succeeded + result.failed + result.skipped == result.processed
        assert len(result.details) == result.processed

    def test_empty_plan_returns_zero_counters(self):
        creds = MagicMock()
        plan = _make_plan([])
        result = execute_plan(creds, plan)

        assert result.processed == 0
        assert result.succeeded == 0
        assert result.failed == 0
        assert result.skipped == 0
        assert result.details == []

    @patch("app.quick_actions.apply_label")
    @patch("app.quick_actions.get_or_create_label", return_value="lbl_1")
    def test_label_without_label_field_uses_default(self, mock_get, mock_apply):
        """Si un item con action 'label' no tiene campo 'label', usa 'Sin etiqueta'."""
        creds = MagicMock()
        items = [
            {"id": "msg1", "subject": "Test", "action": "label", "reason": "test"},
        ]
        plan = _make_plan(items)
        result = execute_plan(creds, plan)

        mock_get.assert_called_once_with(creds, "Sin etiqueta")
        assert result.succeeded == 1


# ---------------------------------------------------------------------------
# Tests para endpoint POST /quick-actions/execute
# Valida: Requisitos 1.3, 2.3, 3.3, 3.6, 6.5
# ---------------------------------------------------------------------------

import os

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client-id")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-client-secret")
os.environ.setdefault("AI_PROVIDER", "ollama")

from fastapi.testclient import TestClient
from app.main import app


class TestQuickActionExecuteEndpoint:
    """Tests para el endpoint POST /quick-actions/execute."""

    def _make_plan_dict(self, items=None):
        """Helper para crear un plan serializado como dict."""
        if items is None:
            items = [
                {"id": "msg1", "subject": "Promo", "action": "archive", "reason": "promo"},
                {"id": "msg2", "subject": "Spam", "action": "delete", "reason": "spam"},
            ]
        summary = {
            "total": len(items),
            "to_archive": sum(1 for i in items if i.get("action") == "archive"),
            "to_delete": sum(1 for i in items if i.get("action") == "delete"),
            "to_label": sum(1 for i in items if i.get("action") == "label"),
            "to_keep": sum(1 for i in items if i.get("action") == "keep"),
        }
        return {"action_type": "clean", "items": items, "summary": summary}

    @patch("app.routers.quick_actions.execute_plan")
    @patch("app.routers.quick_actions.invalidate_email_cache")
    @patch("app.deps.get_creds", return_value=MagicMock())
    def test_execute_returns_ok_with_result(self, mock_creds, mock_cache, mock_exec):
        mock_result = QuickActionResult(processed=2, succeeded=2, failed=0, skipped=0, details=[
            {"id": "msg1", "subject": "Promo", "action": "archive", "success": True, "error": None},
            {"id": "msg2", "subject": "Spam", "action": "delete", "success": True, "error": None},
        ])
        mock_exec.return_value = mock_result

        client = TestClient(app)
        resp = client.post("/quick-actions/execute", json={
            "plan": self._make_plan_dict(),
            "excluded_ids": [],
        })

        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["data"]["processed"] == 2
        assert body["data"]["succeeded"] == 2
        mock_cache.assert_called_once()

    @patch("app.routers.quick_actions.execute_plan")
    @patch("app.routers.quick_actions.invalidate_email_cache")
    @patch("app.deps.get_creds", return_value=MagicMock())
    def test_execute_passes_excluded_ids(self, mock_creds, mock_cache, mock_exec):
        mock_result = QuickActionResult(processed=2, succeeded=1, failed=0, skipped=1, details=[])
        mock_exec.return_value = mock_result

        client = TestClient(app)
        resp = client.post("/quick-actions/execute", json={
            "plan": self._make_plan_dict(),
            "excluded_ids": ["msg1"],
        })

        assert resp.status_code == 200
        # Verify excluded_ids was passed through
        call_kwargs = mock_exec.call_args
        assert call_kwargs[1]["excluded_ids"] == ["msg1"]

    def test_execute_returns_401_when_not_authenticated(self):
        from fastapi import HTTPException
        with patch("app.routers.quick_actions.get_creds", side_effect=HTTPException(status_code=401, detail="No autenticado.")):
            client = TestClient(app)
            resp = client.post("/quick-actions/execute", json={
                "plan": self._make_plan_dict(),
                "excluded_ids": [],
            })
            assert resp.status_code == 401

    @patch("app.routers.quick_actions.execute_plan", side_effect=Exception("something broke"))
    @patch("app.routers.quick_actions.invalidate_email_cache")
    @patch("app.deps.get_creds", return_value=MagicMock())
    def test_execute_returns_500_on_error(self, mock_creds, mock_cache, mock_exec):
        client = TestClient(app)
        resp = client.post("/quick-actions/execute", json={
            "plan": self._make_plan_dict(),
            "excluded_ids": [],
        })

        assert resp.status_code == 500
        body = resp.json()
        assert body["status"] == "error"
        assert body["code"] == "EXECUTION_ERROR"
