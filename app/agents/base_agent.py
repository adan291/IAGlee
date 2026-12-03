"""Clase base para todos los agentes."""
import logging
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


class AgentResult:
    """Resultado de la ejecución de un agente."""

    def __init__(self, agent_name: str):
        self.agent_name = agent_name
        self.started_at = datetime.now(timezone.utc).isoformat()
        self.steps: list[dict] = []
        self.status = "running"
        self.summary = ""

    def add_step(self, action: str, target: str, result: str, success: bool = True):
        """Registra un paso ejecutado."""
        self.steps.append({
            "action": action,
            "target": target,
            "result": result,
            "success": success,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def finish(self, summary: str):
        """Marca la ejecución como completada."""
        self.status = "completed"
        self.summary = summary

    def fail(self, error: str):
        """Marca la ejecución como fallida."""
        self.status = "failed"
        self.summary = error

    def to_dict(self) -> dict:
        return {
            "agent": self.agent_name,
            "status": self.status,
            "started_at": self.started_at,
            "steps": self.steps,
            "summary": self.summary,
            "total_steps": len(self.steps),
            "successful_steps": sum(1 for s in self.steps if s["success"]),
        }


class BaseAgent(ABC):
    """Clase base para agentes especializados."""

    name: str = "base"
    description: str = ""

    def __init__(self, credentials, steering_rules: dict | None = None):
        self.credentials = credentials
        self.steering_rules = steering_rules or {}
        self.logger = logging.getLogger(f"agent.{self.name}")

    @abstractmethod
    def execute(self, task: str, params: dict | None = None) -> AgentResult:
        """Ejecuta una tarea. Cada agente implementa su lógica."""
        ...

    def get_rules(self, category: str) -> list[dict]:
        """Obtiene reglas de steering para una categoría."""
        return self.steering_rules.get(category, [])

    def get_info(self) -> dict:
        """Retorna información del agente."""
        return {
            "name": self.name,
            "description": self.description,
            "available_tasks": self.available_tasks(),
        }

    @abstractmethod
    def available_tasks(self) -> list[str]:
        """Lista de tareas que puede ejecutar este agente."""
        ...
