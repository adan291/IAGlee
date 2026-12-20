"""Router de acciones rápidas con IA."""
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.quick_actions import generate_clean_plan, generate_label_plan, generate_organize_plan, generate_custom_plan, execute_plan, QuickActionPlan
from app.ai_engine import RateLimitError
from app.cache import invalidate_email_cache
from app.deps import get_creds, limiter
from app.schemas import QuickActionRequest, CustomActionRequest, ExecutePlanRequest

router = APIRouter(prefix="/quick-actions", tags=["quick-actions"])


def _handle_ai_error(e: Exception):
    """Manejo común de errores de IA."""
    if isinstance(e, RateLimitError):
        return JSONResponse(status_code=429, content={
            "status": "error", "detail": "Límite de Gemini alcanzado.", "code": "RATE_LIMITED", "retry_after": 60,
        })
    return JSONResponse(status_code=503, content={
        "status": "error", "detail": str(e), "code": "AI_UNAVAILABLE",
    })


@router.post("/clean")
@limiter.limit("15/minute")
def quick_action_clean(request: Request, body: QuickActionRequest):
    """Genera un plan de limpieza de correos con IA."""
    try:
        plan = generate_clean_plan(get_creds(), max_emails=body.max_emails)
        return {"status": "ok", "data": plan.model_dump()}
    except (RateLimitError, ConnectionError, RuntimeError) as e:
        return _handle_ai_error(e)


@router.post("/auto-label")
@limiter.limit("15/minute")
def quick_action_auto_label(request: Request, body: QuickActionRequest):
    """Genera un plan de auto-etiquetado con IA."""
    try:
        plan = generate_label_plan(get_creds(), max_emails=body.max_emails)
        return {"status": "ok", "data": plan.model_dump()}
    except (RateLimitError, ConnectionError, RuntimeError) as e:
        return _handle_ai_error(e)


@router.post("/organize")
@limiter.limit("15/minute")
def quick_action_organize(request: Request, body: QuickActionRequest):
    """Genera un plan de organización con IA."""
    try:
        plan = generate_organize_plan(get_creds(), max_emails=body.max_emails)
        return {"status": "ok", "data": plan.model_dump()}
    except (RateLimitError, ConnectionError, RuntimeError) as e:
        return _handle_ai_error(e)


@router.post("/custom")
@limiter.limit("15/minute")
def quick_action_custom(request: Request, body: CustomActionRequest):
    """Genera un plan de acción personalizada con IA."""
    try:
        plan = generate_custom_plan(get_creds(), prompt=body.prompt, action_type=body.action_type, max_emails=body.max_emails)
        return {"status": "ok", "data": plan.model_dump()}
    except (RateLimitError, ConnectionError, RuntimeError) as e:
        return _handle_ai_error(e)


@router.post("/execute")
@limiter.limit("15/minute")
def quick_action_execute(request: Request, body: ExecutePlanRequest):
    """Ejecuta un plan de acciones rápidas confirmado por el usuario."""
    creds = get_creds()
    try:
        plan = QuickActionPlan(**body.plan)
        result = execute_plan(creds, plan, excluded_ids=body.excluded_ids)
        invalidate_email_cache()
        return {"status": "ok", "data": result.model_dump()}
    except Exception as e:
        return JSONResponse(status_code=500, content={
            "status": "error", "detail": f"Error ejecutando plan: {e}", "code": "EXECUTION_ERROR",
        })
