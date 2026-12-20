"""Router para endpoints misceláneos: skills, hooks, steering, MCP, AI, command."""
from fastapi import APIRouter, HTTPException, Query, Request

from app.skills import SKILLS_REGISTRY
from app.steering.loader import load_rules, reload_rules
from app.hooks.hook_engine import hook_engine
from app.mcp.server import get_tools_schema, execute_tool
from app.ai_engine import get_provider_status, reset_provider
from app.agents import CommandAgent
from app.deps import get_creds, limiter
from app.schemas import SkillRequest, MCPToolRequest, CommandRequest

router = APIRouter(tags=["misc"])


# ─── Skills ─────────────────────────────────────────────

@router.get("/skills")
def list_skills():
    """Lista todas las skills disponibles."""
    skills = [{"name": k, "description": v["description"], "agent": v["agent"]} for k, v in SKILLS_REGISTRY.items()]
    return {"status": "ok", "data": {"skills": skills}}


@router.post("/skills/execute")
def execute_skill(request: SkillRequest):
    """Ejecuta una skill por nombre."""
    skill = SKILLS_REGISTRY.get(request.skill_name)
    if not skill:
        raise HTTPException(status_code=404, detail=f"Skill no encontrada: {request.skill_name}")
    result = skill["fn"](get_creds(), **(request.params or {}))
    return {"status": "ok", "data": result}


# ─── Hooks ──────────────────────────────────────────────

@router.get("/hooks")
def list_hooks():
    """Lista todos los hooks registrados."""
    return {"status": "ok", "data": {"hooks": hook_engine.list_hooks()}}


@router.get("/hooks/log")
def get_hook_log(limit: int = Query(default=50, le=200)):
    """Retorna el log de ejecuciones de hooks."""
    return {"status": "ok", "data": {"log": hook_engine.get_log(limit)}}


@router.post("/hooks/trigger/{event}")
def trigger_hook(event: str):
    """Dispara manualmente un evento de hook."""
    results = hook_engine.trigger(event)
    return {"status": "ok", "data": {"event": event, "results": results}}


# ─── Steering ───────────────────────────────────────────

@router.get("/steering/rules")
def get_steering_rules():
    """Retorna las reglas de steering actuales."""
    return {"status": "ok", "data": load_rules()}


@router.post("/steering/reload")
def reload_steering():
    """Recarga las reglas de steering desde el archivo YAML."""
    rules = reload_rules()
    return {"status": "ok", "data": rules, "message": "Reglas recargadas"}


# ─── MCP ────────────────────────────────────────────────

@router.get("/mcp/tools")
def mcp_list_tools():
    """Lista herramientas MCP disponibles."""
    return {"status": "ok", "data": {"tools": get_tools_schema()}}


@router.post("/mcp/execute")
@limiter.limit("15/minute")
def mcp_execute(request: Request, body: MCPToolRequest):
    """Ejecuta una herramienta MCP."""
    try:
        result = execute_tool(body.tool_name, body.arguments or {}, get_creds())
        return {"status": "ok", "data": result}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── AI Provider ────────────────────────────────────────

@router.get("/ai/status")
def ai_status():
    """Retorna el estado del provider de IA activo."""
    return {"status": "ok", "data": get_provider_status()}


@router.post("/ai/reset")
def ai_reset():
    """Resetea el provider de IA al configurado originalmente."""
    provider = reset_provider()
    return {"status": "ok", "data": {"provider": provider}, "message": f"Provider reseteado a {provider}"}


# ─── Command (legacy) ───────────────────────────────────

@router.post("/command")
@limiter.limit("15/minute")
def natural_command(request: Request, body: CommandRequest):
    """Ejecuta un comando en lenguaje natural (usa el Command Agent)."""
    agent = CommandAgent(get_creds(), load_rules())
    result = agent.execute("plan_and_execute", {"instruction": body.instruction})
    return {"status": "ok", "data": result.to_dict()}
