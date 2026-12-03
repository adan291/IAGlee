"""Tests para el flujo de confirmación de acciones destructivas en endpoints."""
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.main import _needs_confirmation as needs_confirmation, DESTRUCTIVE_TASKS

# Los routers importan get_creds directamente; sin esto los tests usarían los tokens reales
pytestmark = pytest.mark.usefixtures("patch_router_creds")


@pytest.fixture
def client():
    """Cliente de test para FastAPI."""
    return TestClient(app, raise_server_exceptions=False)


# ─── Tests de needs_confirmation ───────────────────────

class TestNeedsConfirmation:
    """Tests para la función auxiliar needs_confirmation."""

    def test_destructive_task_with_confirm_deletes_true_and_not_confirmed(self):
        """Tarea destructiva sin confirmar y confirm_deletes=true requiere confirmación."""
        with patch("app.steering.loader.get_confirm_deletes", return_value=True):
            assert needs_confirmation("clean_spam", False) is True
            assert needs_confirmation("remove_duplicates", False) is True

    def test_destructive_task_with_confirmed_true(self):
        """Tarea destructiva ya confirmada no requiere confirmación."""
        with patch("app.steering.loader.get_confirm_deletes", return_value=True):
            assert needs_confirmation("clean_spam", True) is False
            assert needs_confirmation("remove_duplicates", True) is False

    def test_destructive_task_with_confirm_deletes_false(self):
        """Tarea destructiva con confirm_deletes=false no requiere confirmación."""
        with patch("app.steering.loader.get_confirm_deletes", return_value=False):
            assert needs_confirmation("clean_spam", False) is False
            assert needs_confirmation("remove_duplicates", False) is False

    def test_non_destructive_task_neverneeds_confirmation(self):
        """Tareas no destructivas nunca requieren confirmación."""
        with patch("app.steering.loader.get_confirm_deletes", return_value=True):
            assert needs_confirmation("classify", False) is False
            assert needs_confirmation("organize", False) is False
            assert needs_confirmation("label_all", False) is False

    def test_destructive_tasks_set_contains_expected_tasks(self):
        """El conjunto de tareas destructivas contiene clean_spam y remove_duplicates."""
        assert "clean_spam" in DESTRUCTIVE_TASKS
        assert "remove_duplicates" in DESTRUCTIVE_TASKS


# ─── Tests de endpoints con flujo de confirmación ───────

def _mock_creds():
    """Retorna credenciales mock."""
    return MagicMock()


def _mock_agent_result(steps=None):
    """Crea un AgentResult mock con steps dados."""
    from app.agents.base_agent import AgentResult
    result = AgentResult("test_agent")
    for step in (steps or []):
        result.add_step(**step)
    result.finish("done")
    return result


class TestEmailEndpointConfirmFlow:
    """Tests del flujo de confirmación en POST /agents/email."""

    @patch("app.steering.loader.get_confirm_deletes", return_value=True)
    @patch("app.deps.get_creds", return_value=MagicMock())
    @patch("app.routers.agents.EmailAgent")
    def test_clean_spam_returns_preview_when_not_confirmed(self, mock_agent_cls, mock_creds, mock_confirm):
        """clean_spam sin confirmar retorna preview con requires_confirmation=true."""
        mock_agent = MagicMock()
        mock_result = _mock_agent_result([
            {"action": "delete", "target": "Spam email 1", "result": "spam detectado"},
            {"action": "delete", "target": "Spam email 2", "result": "spam detectado"},
        ])
        mock_agent.execute.return_value = mock_result
        mock_agent_cls.return_value = mock_agent

        client = TestClient(app, raise_server_exceptions=False)
        response = client.post("/agents/email", json={"task": "clean_spam"})

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["requires_confirmation"] is True
        assert data["action"] == "delete"
        assert data["preview"]["count"] == 2
        assert len(data["preview"]["items"]) == 2
        # Verificar que se pasó preview=True al agente
        call_params = mock_agent.execute.call_args[0][1]
        assert call_params.get("preview") is True

    @patch("app.steering.loader.get_confirm_deletes", return_value=True)
    @patch("app.deps.get_creds", return_value=MagicMock())
    @patch("app.routers.agents.EmailAgent")
    def test_clean_spam_executes_when_confirmed(self, mock_agent_cls, mock_creds, mock_confirm):
        """clean_spam con confirmed=true ejecuta la eliminación."""
        mock_agent = MagicMock()
        mock_result = _mock_agent_result([
            {"action": "delete", "target": "Spam 1", "result": "spam eliminado"},
        ])
        mock_agent.execute.return_value = mock_result
        mock_agent_cls.return_value = mock_agent

        client = TestClient(app, raise_server_exceptions=False)
        response = client.post("/agents/email", json={"task": "clean_spam", "confirmed": True})

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["confirmed"] is True
        assert data["deleted"] == 1
        assert "results" in data

    @patch("app.steering.loader.get_confirm_deletes", return_value=False)
    @patch("app.deps.get_creds", return_value=MagicMock())
    @patch("app.routers.agents.EmailAgent")
    def test_clean_spam_executes_directly_when_confirm_deletes_false(self, mock_agent_cls, mock_creds, mock_confirm):
        """clean_spam ejecuta directamente cuando confirm_deletes=false."""
        mock_agent = MagicMock()
        mock_result = _mock_agent_result([
            {"action": "delete", "target": "Spam 1", "result": "spam eliminado"},
        ])
        mock_agent.execute.return_value = mock_result
        mock_agent_cls.return_value = mock_agent

        client = TestClient(app, raise_server_exceptions=False)
        response = client.post("/agents/email", json={"task": "clean_spam"})

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["confirmed"] is True
        assert data["deleted"] == 1

    @patch("app.deps.get_creds", return_value=MagicMock())
    @patch("app.routers.agents.EmailAgent")
    def test_non_destructive_task_returns_normal_result(self, mock_agent_cls, mock_creds):
        """Tareas no destructivas retornan resultado normal sin flujo de confirmación."""
        mock_agent = MagicMock()
        mock_result = _mock_agent_result([
            {"action": "classify", "target": "Email 1", "result": "trabajo"},
        ])
        mock_agent.execute.return_value = mock_result
        mock_agent_cls.return_value = mock_agent

        client = TestClient(app, raise_server_exceptions=False)
        response = client.post("/agents/email", json={"task": "classify"})

        assert response.status_code == 200
        data = response.json()["data"]
        # Resultado normal del agente (to_dict)
        assert "agent" in data
        assert "status" in data


class TestDriveEndpointConfirmFlow:
    """Tests del flujo de confirmación en POST /agents/drive."""

    @patch("app.steering.loader.get_confirm_deletes", return_value=True)
    @patch("app.deps.get_creds", return_value=MagicMock())
    @patch("app.routers.agents.DriveAgent")
    def test_remove_duplicates_returns_preview_when_not_confirmed(self, mock_agent_cls, mock_creds, mock_confirm):
        """remove_duplicates sin confirmar retorna preview con requires_confirmation=true."""
        mock_agent = MagicMock()
        mock_result = _mock_agent_result([
            {"action": "duplicate", "target": "file1.pdf", "result": "3 copias encontradas"},
        ])
        mock_agent.execute.return_value = mock_result
        mock_agent_cls.return_value = mock_agent

        client = TestClient(app, raise_server_exceptions=False)
        response = client.post("/agents/drive", json={"task": "remove_duplicates"})

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["requires_confirmation"] is True
        assert data["action"] == "delete"
        assert data["preview"]["count"] == 1

    @patch("app.steering.loader.get_confirm_deletes", return_value=True)
    @patch("app.deps.get_creds", return_value=MagicMock())
    @patch("app.routers.agents.DriveAgent")
    def test_remove_duplicates_executes_when_confirmed(self, mock_agent_cls, mock_creds, mock_confirm):
        """remove_duplicates con confirmed=true ejecuta la eliminación."""
        mock_agent = MagicMock()
        mock_result = _mock_agent_result([
            {"action": "delete_duplicate", "target": "file1.pdf", "result": "eliminado"},
        ])
        mock_agent.execute.return_value = mock_result
        mock_agent_cls.return_value = mock_agent

        client = TestClient(app, raise_server_exceptions=False)
        response = client.post("/agents/drive", json={"task": "remove_duplicates", "confirmed": True})

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["confirmed"] is True
        assert data["deleted"] == 1




