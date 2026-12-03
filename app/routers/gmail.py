"""Router de Gmail: listado, clasificación y organización de correos."""
from typing import Optional

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse

from app.gmail_service import (
    list_emails, get_email_content, apply_label,
    archive_email, delete_email, get_or_create_label,
    list_labels_with_counts,
)
from app.ai_engine import classify_email, RateLimitError
from app.cache import cache_emails, get_cached_emails, invalidate_email_cache, invalidate_provider_email_cache, save_classifications, get_classifications
from app.deps import get_creds, limiter
from app.services.multi_email import MultiProviderEmailService
from app.providers.exceptions import ProviderNotConnectedError, TokenRefreshError

router = APIRouter(prefix="/gmail", tags=["gmail"])

# Instancia del servicio multi-proveedor de email
_multi_email_service = MultiProviderEmailService()


def _classify_by_labels(labels: list[str], sender: str, subject: str) -> dict:
    """Clasifica un correo usando los labels de Gmail sin IA."""
    label_set = set(labels)
    gmail_categories = {
        "CATEGORY_PRIMARY": "principal", "CATEGORY_PROMOTIONS": "promociones",
        "CATEGORY_SOCIAL": "social", "CATEGORY_UPDATES": "notificaciones",
        "CATEGORY_FORUMS": "foros", "SPAM": "spam", "TRASH": "papelera",
    }

    category = "otro"
    for label, cat_name in gmail_categories.items():
        if label in label_set:
            category = cat_name
            break

    tags = []
    if "STARRED" in label_set:
        tags.append("destacado")
    if "IMPORTANT" in label_set:
        tags.append("importante")
    if "UNREAD" in label_set:
        tags.append("no leído")

    action_map = {
        "principal": "keep", "promociones": "archive", "social": "keep",
        "notificaciones": "label", "foros": "label", "spam": "delete",
        "papelera": "delete", "otro": "keep",
    }
    action = action_map.get(category, "keep")
    if "destacado" in tags or "importante" in tags:
        action = "keep"

    return {
        "category": category, "action": action, "tags": tags,
        "labels": [l for l in labels if not l.startswith("CATEGORY_") and l not in
                   ("INBOX", "UNREAD", "IMPORTANT", "STARRED", "SENT", "DRAFT", "TRASH", "SPAM")],
    }


@router.get("/emails")
def get_emails(
    provider: Optional[str] = Query(None, description="Provider filter: google, microsoft, or omit for all"),
    query: str = "",
    max_results: int = Query(default=20, le=100),
    page_token: str = "",
):
    """Lista correos de un proveedor específico o de todos los conectados.

    Si se especifica provider, retorna solo correos de ese proveedor.
    Si se omite, agrega correos de todos los proveedores conectados ordenados por fecha desc.
    """
    # Construir cache key con namespace de proveedor
    provider_ns = provider or "all"
    cache_key = f"emails:{query}:{max_results}:{page_token}"
    cached = get_cached_emails(cache_key, provider_id=provider_ns)
    if cached:
        return {"status": "ok", "data": cached, "cached": True}

    try:
        data = _multi_email_service.list_emails(
            provider=provider, query=query, max_results=max_results, page_token=page_token
        )
    except ProviderNotConnectedError as exc:
        return JSONResponse(status_code=401, content={
            "status": "error",
            "detail": f"El proveedor '{exc.provider_id}' no está conectado. Conéctalo de nuevo.",
            "code": "PROVIDER_NOT_CONNECTED",
        })
    except TokenRefreshError as exc:
        # El token expiró y no se pudo refrescar: el usuario debe reconectar
        return JSONResponse(status_code=401, content={
            "status": "error",
            "detail": f"La sesión de '{exc.provider_id}' expiró. Vuelve a conectar la cuenta.",
            "code": "PROVIDER_NOT_CONNECTED",
        })
    except Exception as exc:
        logger.error("Error listando emails (provider=%s): %s", provider, exc)
        return JSONResponse(status_code=500, content={
            "status": "error",
            "detail": "No se pudieron cargar los correos. Inténtalo de nuevo.",
            "code": "INTERNAL_ERROR",
        })

    cache_emails(cache_key, data, provider_id=provider_ns)
    return {"status": "ok", "data": data}


@router.get("/email/{msg_id}")
def get_email(
    msg_id: str,
    provider: Optional[str] = Query("google", description="Provider: google or microsoft. Defaults to google for backward compat."),
):
    """Obtiene el contenido completo de un correo de un proveedor específico.

    El parámetro provider es opcional y por defecto es 'google' para mantener
    compatibilidad con clientes existentes.
    """
    try:
        data = _multi_email_service.get_email(provider=provider, msg_id=msg_id)
    except ProviderNotConnectedError as exc:
        return JSONResponse(status_code=401, content={
            "status": "error",
            "detail": f"Provider '{exc.provider_id}' is not connected",
            "code": "PROVIDER_NOT_CONNECTED",
        })
    return {"status": "ok", "data": data}


@router.post("/email/{msg_id}/classify")
@limiter.limit("15/minute")
def classify_single_email(request: Request, msg_id: str):
    """Clasifica un correo con IA."""
    email = get_email_content(get_creds(), msg_id)
    try:
        classification = classify_email(email["from"], email["subject"], email["body"])
    except RateLimitError:
        return JSONResponse(status_code=429, content={
            "status": "error", "detail": "Límite de Gemini alcanzado.", "code": "RATE_LIMIT",
        })
    except (ConnectionError, RuntimeError) as e:
        return JSONResponse(status_code=503, content={
            "status": "error", "detail": str(e), "code": "AI_UNAVAILABLE",
        })
    return {"status": "ok", "data": {"email": email, "classification": classification}}


@router.get("/emails/classify-local")
def classify_all_local(max_results: int = Query(default=20, le=100)):
    """Clasifica correos usando labels de Gmail, sin IA."""
    creds = get_creds()
    data = list_emails(creds, max_results=max_results)
    emails = data["emails"]
    email_ids = [e["id"] for e in emails]

    cached_cls = get_classifications(email_ids)
    result = {}
    for email in emails:
        eid = email["id"]
        if eid in cached_cls:
            result[eid] = cached_cls[eid]
        else:
            result[eid] = _classify_by_labels(
                email.get("labels", []), email.get("from", ""), email.get("subject", "")
            )

    new_cls = {eid: cls for eid, cls in result.items() if eid not in cached_cls}
    if new_cls:
        save_classifications(new_cls)
    return {"status": "ok", "data": result}


@router.get("/labels")
def get_labels():
    """Obtiene todas las etiquetas de Gmail con contadores."""
    try:
        creds = get_creds()
    except Exception:
        return {"status": "ok", "data": []}
    return {"status": "ok", "data": list_labels_with_counts(creds)}


@router.post("/auto-organize")
@limiter.limit("15/minute")
def auto_organize_gmail(request: Request, max_emails: int = Query(default=10, le=50)):
    """Organiza correos usando labels de Gmail. Usa IA solo para correos sin categoría clara."""
    creds = get_creds()
    data = list_emails(creds, max_results=max_emails)
    emails_summary = data["emails"]
    results = []

    local_actions = {
        "promociones": "archive", "spam": "delete", "papelera": "delete",
        "social": None, "notificaciones": None, "foros": None, "principal": None, "otro": None,
    }

    for email_summary in emails_summary:
        eid = email_summary["id"]
        local_cls = _classify_by_labels(
            email_summary.get("labels", []), email_summary.get("from", ""), email_summary.get("subject", ""),
        )
        category = local_cls["category"]
        local_action = local_actions.get(category)
        action_taken = None
        classification = local_cls

        if local_action == "archive":
            archive_email(creds, eid)
            action_taken = "archived"
        elif local_action == "delete":
            delete_email(creds, eid)
            action_taken = "deleted"
        elif category == "otro":
            try:
                email = get_email_content(creds, eid)
                ai_cls = classify_email(email["from"], email["subject"], email["body"])
                classification = ai_cls
                if ai_cls.get("action") == "archive":
                    archive_email(creds, eid)
                    action_taken = "archived"
                elif ai_cls.get("action") == "label" and ai_cls.get("label"):
                    label_id = get_or_create_label(creds, ai_cls["label"])
                    apply_label(creds, eid, label_id)
                    action_taken = f"labeled:{ai_cls['label']}"
            except (RateLimitError, ConnectionError, RuntimeError):
                action_taken = "skipped:ai_unavailable"

        results.append({
            "id": eid, "subject": email_summary.get("subject", ""),
            "classification": classification, "action_taken": action_taken or "sin cambios",
        })

    invalidate_email_cache()
    return {"status": "ok", "data": {"processed": len(results), "results": results}}
