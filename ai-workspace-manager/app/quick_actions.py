"""Módulo de acciones rápidas con IA para gestión de correos."""

import json
import logging

from pydantic import BaseModel

from app.ai_engine import RateLimitError, _ask_ai
from app.gmail_service import (
    list_emails,
    archive_email,
    delete_email,
    get_or_create_label,
    apply_label,
    GmailServiceError,
)

logger = logging.getLogger(__name__)

# Acciones válidas que puede sugerir la IA
VALID_ACTIONS: set[str] = {"archive", "delete", "label", "keep"}

# ─── Prompts de IA ──────────────────────────────────────

CLEAN_EMAILS_PROMPT = """Analiza estos correos y determina cuáles deben limpiarse.
Para cada correo, decide: "archive" (promociones antiguas, newsletters),
"delete" (spam, basura), o "keep" (importante, personal, trabajo).

Responde con un JSON array. Cada elemento:
{{"id": "...", "action": "archive|delete|keep", "reason": "motivo breve"}}

Correos:
{emails_json}"""

AUTO_LABEL_PROMPT = """Analiza estos correos y sugiere etiquetas semánticas.
Usa categorías como: Facturas, Trabajo, Personal, Compras, Viajes,
Suscripciones, Bancos, Gobierno, Salud, u otras que sean apropiadas.

Para cada correo, responde con un JSON array. Cada elemento:
{{"id": "...", "action": "label", "label": "NombreEtiqueta", "reason": "motivo breve"}}

Correos:
{emails_json}"""

ORGANIZE_EMAILS_PROMPT = """Analiza estos correos y genera un plan de organización completo.
Para cada correo, decide la mejor acción: "archive", "delete", "label", o "keep".
Si la acción es "label", incluye el campo "label" con el nombre de la etiqueta.

Responde con un JSON array. Cada elemento:
{{"id": "...", "action": "archive|delete|label|keep", "label": "NombreEtiqueta o null", "reason": "motivo breve"}}

Correos:
{emails_json}"""

CUSTOM_ACTION_PROMPT = """Eres un asistente de gestión de correo.
El usuario quiere: {user_prompt}

Analiza estos correos y responde con un JSON array.
Cada elemento: {{"id": "...", "action": "{action_type}", "reason": "motivo"}}
Si action_type es "label", incluye también "label": "NombreEtiqueta".

Correos:
{emails_json}"""


class QuickActionPlan(BaseModel):
    """Plan de acciones generado por IA antes de ejecutar."""
    action_type: str          # "clean", "auto_label", "organize", "custom"
    items: list[dict]         # [{id, subject, from, action, label, reason}]
    summary: dict             # {total, to_archive, to_delete, to_label, to_keep}


class QuickActionResult(BaseModel):
    """Resultado de la ejecución de un plan."""
    processed: int
    succeeded: int
    failed: int
    skipped: int
    details: list[dict]       # [{id, subject, action, success, error}]


def _build_summary(items: list[dict]) -> dict:
    """Calcula los contadores del resumen a partir de la lista de items.

    Cuenta cuántos items hay por cada tipo de acción y retorna un diccionario
    con el total y los contadores individuales.
    """
    return {
        "total": len(items),
        "to_archive": sum(1 for item in items if item.get("action") == "archive"),
        "to_delete": sum(1 for item in items if item.get("action") == "delete"),
        "to_label": sum(1 for item in items if item.get("action") == "label"),
        "to_keep": sum(1 for item in items if item.get("action") == "keep"),
    }


def _filter_valid_items(raw_items: list[dict], email_ids: set[str]) -> list[dict]:
    """Filtra items con acción válida, reason no vacío e id presente en los correos.

    Omite items malformados sin lanzar excepción. Solo incluye items que:
    - Tienen un campo 'action' con valor en VALID_ACTIONS
    - Tienen un campo 'reason' no vacío (string con contenido después de strip)
    - Tienen un campo 'id' presente en el conjunto email_ids
    """
    valid: list[dict] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        action = item.get("action")
        reason = item.get("reason")
        item_id = item.get("id")
        if (
            isinstance(action, str)
            and action in VALID_ACTIONS
            and isinstance(reason, str)
            and reason.strip()
            and isinstance(item_id, str)
            and item_id in email_ids
        ):
            valid.append(item)
    return valid


def _extract_items_list(response: object) -> list:
    """Extrae la lista de items de la respuesta de IA.

    Si la respuesta ya es una lista, la retorna directamente.
    Si es un dict con una clave que contiene una lista, extrae esa lista.
    """
    if isinstance(response, list):
        return response
    if isinstance(response, dict):
        for key in ("items", "emails", "correos", "results", "data"):
            if key in response and isinstance(response[key], list):
                return response[key]
        # Si tiene una sola clave con valor lista, usarla
        for value in response.values():
            if isinstance(value, list):
                return value
    return []


def generate_clean_plan(credentials, max_emails: int = 20) -> QuickActionPlan:
    """Analiza correos y genera plan de limpieza (archivar promos, eliminar spam).

    Obtiene correos del inbox, los envía al Motor IA con el prompt de limpieza,
    filtra la respuesta y construye el plan.
    """
    try:
        result = list_emails(credentials, max_results=max_emails)
        emails = result.get("emails", []) if isinstance(result, dict) else []

        emails_data = [
            {"id": e["id"], "from": e["from"], "subject": e["subject"], "snippet": e["snippet"]}
            for e in emails
        ]
        email_ids = {e["id"] for e in emails}

        emails_json = json.dumps(emails_data, ensure_ascii=False)
        prompt = CLEAN_EMAILS_PROMPT.format(emails_json=emails_json)

        response = _ask_ai(prompt)
        raw_items = _extract_items_list(response)
        filtered_items = _filter_valid_items(raw_items, email_ids)
        summary = _build_summary(filtered_items)

        return QuickActionPlan(action_type="clean", items=filtered_items, summary=summary)

    except RateLimitError:
        raise
    except (ConnectionError, RuntimeError):
        raise
    except Exception as e:
        logger.error("Error generando plan de limpieza: %s", e)
        raise RuntimeError(f"Error al generar plan de limpieza: {e}") from e


def generate_label_plan(credentials, max_emails: int = 20) -> QuickActionPlan:
    """Analiza correos y genera plan de auto-etiquetado con categorías semánticas.

    Obtiene correos del inbox, los envía al Motor IA con el prompt de etiquetado,
    filtra la respuesta y construye el plan.
    """
    try:
        result = list_emails(credentials, max_results=max_emails)
        emails = result.get("emails", []) if isinstance(result, dict) else []

        emails_data = [
            {"id": e["id"], "from": e["from"], "subject": e["subject"], "snippet": e["snippet"]}
            for e in emails
        ]
        email_ids = {e["id"] for e in emails}

        emails_json = json.dumps(emails_data, ensure_ascii=False)
        prompt = AUTO_LABEL_PROMPT.format(emails_json=emails_json)

        response = _ask_ai(prompt)
        raw_items = _extract_items_list(response)
        filtered_items = _filter_valid_items(raw_items, email_ids)
        summary = _build_summary(filtered_items)

        return QuickActionPlan(action_type="auto_label", items=filtered_items, summary=summary)

    except RateLimitError:
        raise
    except (ConnectionError, RuntimeError):
        raise
    except Exception as e:
        logger.error("Error generando plan de etiquetado: %s", e)
        raise RuntimeError(f"Error al generar plan de etiquetado: {e}") from e


def generate_organize_plan(credentials, max_emails: int = 20) -> QuickActionPlan:
    """Analiza correos y genera plan de organización completo.

    Obtiene correos del inbox, los envía al Motor IA con el prompt de organización,
    filtra la respuesta y construye el plan.
    """
    try:
        result = list_emails(credentials, max_results=max_emails)
        emails = result.get("emails", []) if isinstance(result, dict) else []

        emails_data = [
            {"id": e["id"], "from": e["from"], "subject": e["subject"], "snippet": e["snippet"]}
            for e in emails
        ]
        email_ids = {e["id"] for e in emails}

        emails_json = json.dumps(emails_data, ensure_ascii=False)
        prompt = ORGANIZE_EMAILS_PROMPT.format(emails_json=emails_json)

        response = _ask_ai(prompt)
        raw_items = _extract_items_list(response)
        filtered_items = _filter_valid_items(raw_items, email_ids)
        summary = _build_summary(filtered_items)

        return QuickActionPlan(action_type="organize", items=filtered_items, summary=summary)

    except RateLimitError:
        raise
    except (ConnectionError, RuntimeError):
        raise
    except Exception as e:
        logger.error("Error generando plan de organización: %s", e)
        raise RuntimeError(f"Error al generar plan de organización: {e}") from e

def generate_custom_plan(credentials, prompt: str, action_type: str, max_emails: int = 20) -> QuickActionPlan:
    """Ejecuta un prompt personalizado del usuario sobre los correos.

    Recibe el prompt del usuario y el tipo de acción, envía al Motor IA
    con CUSTOM_ACTION_PROMPT, filtra la respuesta y construye el plan.
    """
    try:
        result = list_emails(credentials, max_results=max_emails)
        emails = result.get("emails", []) if isinstance(result, dict) else []

        emails_data = [
            {"id": e["id"], "from": e["from"], "subject": e["subject"], "snippet": e["snippet"]}
            for e in emails
        ]
        email_ids = {e["id"] for e in emails}

        emails_json = json.dumps(emails_data, ensure_ascii=False)
        formatted_prompt = CUSTOM_ACTION_PROMPT.format(
            user_prompt=prompt,
            action_type=action_type,
            emails_json=emails_json,
        )

        response = _ask_ai(formatted_prompt)
        raw_items = _extract_items_list(response)
        filtered_items = _filter_valid_items(raw_items, email_ids)
        summary = _build_summary(filtered_items)

        return QuickActionPlan(action_type="custom", items=filtered_items, summary=summary)

    except RateLimitError:
        raise
    except (ConnectionError, RuntimeError):
        raise
    except Exception as e:
        logger.error("Error generando plan personalizado: %s", e)
        raise RuntimeError(f"Error al generar plan personalizado: {e}") from e



def execute_plan(credentials, plan: QuickActionPlan, excluded_ids: list[str] | None = None) -> QuickActionResult:
    """Ejecuta un plan de acciones rápidas, excluyendo los IDs indicados.

    Itera los items del plan y ejecuta la acción correspondiente para cada uno.
    Los items con ID en excluded_ids se saltan. Si se alcanza el rate limit
    de Gmail, los items restantes se marcan como skipped. Fallos individuales
    se registran sin detener la ejecución del resto.

    Args:
        credentials: Credenciales de Google OAuth.
        plan: Plan de acciones generado por IA.
        excluded_ids: Lista opcional de IDs de correos a excluir de la ejecución.

    Returns:
        QuickActionResult con contadores y detalle por correo.
    """
    excluded = set(excluded_ids or [])
    details: list[dict] = []
    succeeded = 0
    failed = 0
    skipped = 0
    rate_limited = False

    for item in plan.items:
        item_id = item["id"]
        subject = item.get("subject", "")
        action = item.get("action", "")

        if item_id in excluded:
            skipped += 1
            details.append({"id": item_id, "subject": subject, "action": action, "success": False, "error": "excluded"})
            continue

        if rate_limited:
            skipped += 1
            details.append({"id": item_id, "subject": subject, "action": action, "success": False, "error": "rate_limited"})
            continue

        try:
            if action == "archive":
                archive_email(credentials, item_id)
            elif action == "delete":
                delete_email(credentials, item_id)
            elif action == "label":
                label_name = item.get("label", "Sin etiqueta")
                label_id = get_or_create_label(credentials, label_name)
                apply_label(credentials, item_id, label_id)
            # "keep" → no se ejecuta ninguna acción

            succeeded += 1
            details.append({"id": item_id, "subject": subject, "action": action, "success": True, "error": None})
        except GmailServiceError as e:
            if e.status_code == 429:
                rate_limited = True
                skipped += 1
                details.append({"id": item_id, "subject": subject, "action": action, "success": False, "error": "rate_limited"})
            else:
                failed += 1
                details.append({"id": item_id, "subject": subject, "action": action, "success": False, "error": str(e)})
        except Exception as e:
            failed += 1
            details.append({"id": item_id, "subject": subject, "action": action, "success": False, "error": str(e)})

    processed = succeeded + failed + skipped
    return QuickActionResult(processed=processed, succeeded=succeeded, failed=failed, skipped=skipped, details=details)
