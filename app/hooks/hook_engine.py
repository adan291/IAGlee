"""Motor de hooks para eventos automáticos."""
import logging
from datetime import datetime, timezone
from typing import Callable, Any

logger = logging.getLogger(__name__)


class HookEngine:
    """Registra y ejecuta hooks cuando ocurren eventos."""

    def __init__(self):
        self._hooks: dict[str, list[dict]] = {}
        self._log: list[dict] = []

    def register(self, event: str, name: str, handler: Callable, **kwargs):
        """Registra un hook para un evento."""
        if event not in self._hooks:
            self._hooks[event] = []
        self._hooks[event].append({
            "name": name,
            "handler": handler,
            "kwargs": kwargs,
        })
        logger.info(f"Hook registrado: {name} → {event}")

    def trigger(self, event: str, data: Any = None) -> list[dict]:
        """Dispara todos los hooks registrados para un evento."""
        results = []
        hooks = self._hooks.get(event, [])
        for hook in hooks:
            try:
                result = hook["handler"](data, **hook["kwargs"])
                entry = {
                    "hook": hook["name"],
                    "event": event,
                    "status": "ok",
                    "result": result,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            except Exception as e:
                entry = {
                    "hook": hook["name"],
                    "event": event,
                    "status": "error",
                    "error": str(e),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                logger.error(f"Hook {hook['name']} falló: {e}")
            self._log.append(entry)
            results.append(entry)
        return results

    def get_log(self, limit: int = 50) -> list[dict]:
        """Retorna el log de ejecuciones recientes."""
        return self._log[-limit:]

    def list_hooks(self) -> dict[str, list[str]]:
        """Lista todos los hooks registrados por evento."""
        return {
            event: [h["name"] for h in hooks]
            for event, hooks in self._hooks.items()
        }

    def clear_log(self):
        """Limpia el log de ejecuciones."""
        self._log.clear()


# Instancia global del motor de hooks
hook_engine = HookEngine()
