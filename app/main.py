"""API principal del AI Workspace Manager — Entry point con routers modulares."""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
import app.config  # noqa: F401 — Validar config antes del arranque

from fastapi.middleware.trustedhost import TrustedHostMiddleware
from app.config import ALLOWED_HOSTS, API_KEY, FRONTEND_URL
from app.security import LocalApiProtectionMiddleware
from app.deps import limiter, get_creds as _get_creds, needs_confirmation as _needs_confirmation, DESTRUCTIVE_TASKS  # noqa: F401 — re-export for tests
from app.cache import init_db, invalidate_email_cache  # noqa: F401
from app.hooks.hook_engine import hook_engine
from app.hooks.on_new_email import on_new_email
from app.hooks.daily_cleanup import daily_cleanup
from app.providers import registry
from app.steering.loader import get_confirm_deletes, load_rules  # noqa: F401 — re-export for tests
from app.agents import EmailAgent, DriveAgent, CommandAgent  # noqa: F401 — re-export for tests
from app.quick_actions import execute_plan, QuickActionPlan  # noqa: F401 — re-export for tests
from app.ai_engine import classify_email  # noqa: F401 — re-export for tests

# Scheduler placeholder for backward compatibility with tests
scheduler = None  # noqa: F841

# Routers
from app.routers import auth, gmail, drive, agents, quick_actions, providers, misc

logger = logging.getLogger(__name__)

# ─── App Setup ──────────────────────────────────────────

def _start_inbox_scheduler():
    """Revisión periódica de AIGlee/Entrada en un hilo (las llamadas a Google son bloqueantes)."""
    from apscheduler.schedulers.background import BackgroundScheduler

    from app.config import INBOX_INTERVAL_MIN
    from app.services.drive_inbox import run_scheduled

    if INBOX_INTERVAL_MIN <= 0:
        return None
    sched = BackgroundScheduler(daemon=True)
    # max_instances=1 + coalesce: si una pasada tarda, no se acumulan ejecuciones
    sched.add_job(run_scheduled, "interval", minutes=INBOX_INTERVAL_MIN, id="aiglee_inbox",
                  max_instances=1, coalesce=True)
    sched.start()
    logger.info("Bandeja AIGlee/Entrada: revisión cada %d min", INBOX_INTERVAL_MIN)
    return sched


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await startup()
    inbox_scheduler = _start_inbox_scheduler()
    yield
    if inbox_scheduler:
        inbox_scheduler.shutdown(wait=False)


app = FastAPI(
    title="AI Workspace Manager",
    description="Gestiona Gmail y Drive con IA - Arquitectura de Agentes",
    version="0.4.0",
    lifespan=lifespan,
)

# Orden: el último añadido es el más externo (Host -> CORS -> API key -> app)
app.add_middleware(LocalApiProtectionMiddleware, api_key=API_KEY, allowed_origins=[FRONTEND_URL])

app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Evita DNS rebinding: solo se aceptan peticiones dirigidas a hosts locales
app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)

# Rate limiter
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(status_code=429, content={
        "status": "error",
        "detail": "Demasiadas peticiones. Espera un momento.",
        "code": "RATE_LIMITED",
        "retry_after": str(exc.detail) if hasattr(exc, 'detail') else "15 per 1 minute",
    })


# ─── Register Routers ───────────────────────────────────

app.include_router(auth.router)
app.include_router(gmail.router)
app.include_router(drive.router)
app.include_router(agents.router)
app.include_router(quick_actions.router)
app.include_router(providers.router)
app.include_router(misc.router)


# ─── Startup ────────────────────────────────────────────

async def startup():
    """Inicializa base de datos, hooks, proveedores y scheduler."""
    init_db()

    # Registrar proveedores Google
    from app.providers.google import GoogleAuthProvider, GmailProvider, GoogleDriveProvider
    registry.register_auth("google", GoogleAuthProvider())
    registry.register_email("google", GmailProvider())
    registry.register_storage("google", GoogleDriveProvider())

    # Registrar proveedores Microsoft
    from app.providers.microsoft import MicrosoftAuthProvider, OutlookProvider, OneDriveProvider
    registry.register_auth("microsoft", MicrosoftAuthProvider())
    registry.register_email("microsoft", OutlookProvider())
    registry.register_storage("microsoft", OneDriveProvider())

    # Registrar hooks
    hook_engine.register("new_email", "auto_classify", on_new_email)
    hook_engine.register("daily_cleanup", "daily_cleanup", daily_cleanup)
    logger.info("AI Workspace Manager iniciado — v0.4.0")


# ─── Root ───────────────────────────────────────────────

@app.get("/")
def root():
    return {
        "app": "AI Workspace Manager",
        "version": "0.4.0",
        "architecture": "agent-based + multi-provider",
        "ai_providers": "gemini + ollama (fallback)",
        "service_providers": registry.list_providers(),
        "docs": "/docs",
        "agents": "/agents",
        "skills": "/skills",
        "hooks": "/hooks",
        "mcp": "/mcp/tools",
        "steering": "/steering/rules",
        "providers": "/providers",
        "ai_status": "/ai/status",
    }
