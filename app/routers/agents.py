"""Router de agentes: email, drive, command y multi_provider agents."""
from typing import Optional

from fastapi import APIRouter, Query, Request

from app.agents import EmailAgent, DriveAgent, CommandAgent, MultiProviderAgent
from app.steering.loader import load_rules
from app.deps import get_creds, limiter, DESTRUCTIVE_TASKS, needs_confirmation
from app.schemas import AgentTaskRequest, CommandRequest

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("")
def list_agents():
    """Lista todos los agentes disponibles y sus tareas."""
    creds = get_creds()
    rules = load_rules()
    agents = [
        EmailAgent(creds, rules).get_info(),
        DriveAgent(creds, rules).get_info(),
        CommandAgent(creds, rules).get_info(),
        MultiProviderAgent(creds, rules).get_info(),
    ]
    return {"status": "ok", "data": {"agents": agents}}


@router.post("/email")
@limiter.limit("15/minute")
def run_email_agent(request: Request, body: AgentTaskRequest):
    """Ejecuta una tarea del agente de email."""
    creds = get_creds()
    agent = EmailAgent(creds, load_rules())

    if needs_confirmation(body.task, body.confirmed):
        preview_params = {**(body.params or {}), "preview": True}
        result = agent.execute(body.task, preview_params)
        preview_items = [
            {"id": step.get("target", ""), "name": step.get("target", ""), "reason": step.get("result", "")}
            for step in result.steps
        ]
        return {"status": "ok", "data": {
            "action": "delete", "requires_confirmation": True,
            "preview": {"count": len(preview_items), "items": preview_items},
        }}

    result = agent.execute(body.task, body.params)
    if body.task in DESTRUCTIVE_TASKS:
        return {"status": "ok", "data": {
            "action": "delete", "confirmed": True,
            "deleted": sum(1 for s in result.steps if s.get("success", True)),
            "results": result.steps,
        }}
    return {"status": "ok", "data": result.to_dict()}


@router.post("/drive")
@limiter.limit("15/minute")
def run_drive_agent(request: Request, body: AgentTaskRequest):
    """Ejecuta una tarea del agente de Drive."""
    creds = get_creds()
    agent = DriveAgent(creds, load_rules())

    if needs_confirmation(body.task, body.confirmed):
        preview_params = {**(body.params or {}), "preview": True}
        result = agent.execute(body.task, preview_params)
        preview_items = [
            {"id": step.get("target", ""), "name": step.get("target", ""), "reason": step.get("result", "")}
            for step in result.steps
        ]
        return {"status": "ok", "data": {
            "action": "delete", "requires_confirmation": True,
            "preview": {"count": len(preview_items), "items": preview_items},
        }}

    result = agent.execute(body.task, body.params)
    if body.task in DESTRUCTIVE_TASKS:
        return {"status": "ok", "data": {
            "action": "delete", "confirmed": True,
            "deleted": sum(1 for s in result.steps if s.get("success", True)),
            "results": result.steps,
        }}
    return {"status": "ok", "data": result.to_dict()}


@router.post("/command")
@limiter.limit("15/minute")
def run_command_agent(request: Request, body: CommandRequest):
    """Ejecuta un comando en lenguaje natural via el agente planificador."""
    agent = CommandAgent(get_creds(), load_rules())
    result = agent.execute("plan_and_execute", {"instruction": body.instruction})
    return {"status": "ok", "data": result.to_dict()}


@router.post("/command/plan")
@limiter.limit("15/minute")
def plan_only(request: Request, body: CommandRequest):
    """Genera un plan sin ejecutar."""
    agent = CommandAgent(get_creds(), load_rules())
    result = agent.execute("plan_only", {"instruction": body.instruction})
    return {"status": "ok", "data": result.to_dict()}


@router.post("/multi_provider")
@limiter.limit("15/minute")
def run_multi_provider_agent(
    request: Request,
    body: AgentTaskRequest,
    provider: Optional[str] = Query(None, description="Proveedor específico: google, microsoft, u omitir para todos"),
):
    """Ejecuta una tarea del agente multi-proveedor.

    Si se especifica el parámetro provider, ejecuta solo contra ese proveedor.
    Si se omite, ejecuta contra todos los proveedores conectados del tipo relevante.
    """
    params = body.params or {}
    if provider:
        params["provider"] = provider

    agent = MultiProviderAgent(get_creds(), load_rules())
    result = agent.execute(body.task, params)
    return {"status": "ok", "data": result.to_dict()}
