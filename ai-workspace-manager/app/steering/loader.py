"""Cargador de reglas de steering desde YAML."""
import os
import yaml

_rules_cache: dict | None = None
RULES_PATH = os.path.join(os.path.dirname(__file__), "rules.yaml")


def load_rules() -> dict:
    """Carga las reglas de steering desde el archivo YAML."""
    global _rules_cache
    if _rules_cache is None:
        with open(RULES_PATH, "r", encoding="utf-8") as f:
            _rules_cache = yaml.safe_load(f)
    return _rules_cache


def reload_rules() -> dict:
    """Recarga las reglas (útil si se editan en caliente)."""
    global _rules_cache
    _rules_cache = None
    return load_rules()


def get_email_rules() -> list[dict]:
    """Retorna las reglas para correos."""
    return load_rules().get("email_rules", [])


def get_drive_rules() -> list[dict]:
    """Retorna las reglas para Drive."""
    return load_rules().get("drive_rules", [])


def get_agent_limits() -> dict:
    """Retorna los límites de los agentes."""
    return load_rules().get("agent_limits", {})


def get_confirm_deletes() -> bool:
    """Retorna si se requiere confirmación para acciones destructivas."""
    return get_agent_limits().get("confirm_deletes", True)

