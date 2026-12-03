"""MCP Server - Expone herramientas via Model Context Protocol.

Este módulo implementa un servidor MCP que permite a clientes externos
(como Kiro, Claude Desktop, etc.) usar las herramientas del workspace manager.

Para ejecutar standalone: python -m app.mcp.server
"""
import json
import sys
from typing import Any

# Registro de herramientas MCP
MCP_TOOLS: list[dict] = []


def mcp_tool(name: str, description: str, params: dict):
    """Decorador para registrar una función como herramienta MCP."""
    def decorator(func):
        MCP_TOOLS.append({
            "name": name,
            "description": description,
            "inputSchema": {
                "type": "object",
                "properties": params,
            },
            "handler": func,
        })
        return func
    return decorator


# ─── Herramientas Gmail ─────────────────────────────────

@mcp_tool("list_emails", "Lista correos recientes de Gmail", {
    "query": {"type": "string", "description": "Filtro de búsqueda"},
    "max_results": {"type": "integer", "description": "Máximo de resultados"},
})
def tool_list_emails(args: dict, credentials) -> Any:
    from app.gmail_service import list_emails
    return list_emails(credentials, args.get("query", ""), args.get("max_results", 20))


@mcp_tool("classify_email", "Clasifica un correo con IA", {
    "message_id": {"type": "string", "description": "ID del correo"},
})
def tool_classify_email(args: dict, credentials) -> Any:
    from app.gmail_service import get_email_content
    from app.ai_engine import classify_email
    email = get_email_content(credentials, args["message_id"])
    return classify_email(email["from"], email["subject"], email["body"])


@mcp_tool("archive_email", "Archiva un correo", {
    "message_id": {"type": "string", "description": "ID del correo"},
})
def tool_archive_email(args: dict, credentials) -> Any:
    from app.gmail_service import archive_email
    archive_email(credentials, args["message_id"])
    return {"status": "archived"}


@mcp_tool("delete_email", "Elimina un correo", {
    "message_id": {"type": "string", "description": "ID del correo"},
})
def tool_delete_email(args: dict, credentials) -> Any:
    from app.gmail_service import delete_email
    delete_email(credentials, args["message_id"])
    return {"status": "deleted"}


# ─── Herramientas Drive ─────────────────────────────────

@mcp_tool("list_files", "Lista archivos de Google Drive", {
    "query": {"type": "string", "description": "Filtro de búsqueda"},
    "max_results": {"type": "integer", "description": "Máximo de resultados"},
})
def tool_list_files(args: dict, credentials) -> Any:
    from app.drive_service import list_files
    return list_files(credentials, args.get("query", ""), args.get("max_results", 50))


@mcp_tool("move_file", "Mueve un archivo a otra carpeta", {
    "file_id": {"type": "string", "description": "ID del archivo"},
    "folder": {"type": "string", "description": "Ruta de carpeta destino"},
})
def tool_move_file(args: dict, credentials) -> Any:
    from app.drive_service import move_file, get_or_create_folder
    folder_id = get_or_create_folder(credentials, args["folder"])
    move_file(credentials, args["file_id"], folder_id)
    return {"status": "moved", "folder": args["folder"]}


@mcp_tool("find_duplicates", "Encuentra archivos duplicados", {})
def tool_find_duplicates(args: dict, credentials) -> Any:
    from app.drive_service import find_duplicates
    return find_duplicates(credentials)


# ─── Herramientas de Agentes ────────────────────────────

@mcp_tool("run_email_agent", "Ejecuta el agente de email", {
    "task": {"type": "string", "description": "Tarea: classify, organize, clean_newsletters, clean_spam, label_all"},
    "max": {"type": "integer", "description": "Máximo de correos a procesar"},
})
def tool_run_email_agent(args: dict, credentials) -> Any:
    from app.agents.email_agent import EmailAgent
    from app.steering.loader import load_rules
    agent = EmailAgent(credentials, load_rules())
    result = agent.execute(args.get("task", "classify"), {"max": args.get("max", 10)})
    return result.to_dict()


@mcp_tool("run_drive_agent", "Ejecuta el agente de Drive", {
    "task": {"type": "string", "description": "Tarea: classify, organize, find_duplicates, remove_duplicates, create_structure"},
    "max": {"type": "integer", "description": "Máximo de archivos a procesar"},
})
def tool_run_drive_agent(args: dict, credentials) -> Any:
    from app.agents.drive_agent import DriveAgent
    from app.steering.loader import load_rules
    agent = DriveAgent(credentials, load_rules())
    result = agent.execute(args.get("task", "classify"), {"max": args.get("max", 20)})
    return result.to_dict()


@mcp_tool("run_command", "Ejecuta un comando en lenguaje natural", {
    "instruction": {"type": "string", "description": "Instrucción en lenguaje natural"},
})
def tool_run_command(args: dict, credentials) -> Any:
    from app.agents.command_agent import CommandAgent
    from app.steering.loader import load_rules
    agent = CommandAgent(credentials, load_rules())
    result = agent.execute("plan_and_execute", {"instruction": args["instruction"]})
    return result.to_dict()


# ─── MCP Protocol Handler ───────────────────────────────

def get_tools_schema() -> list[dict]:
    """Retorna el schema de todas las herramientas MCP."""
    return [
        {
            "name": t["name"],
            "description": t["description"],
            "inputSchema": t["inputSchema"],
        }
        for t in MCP_TOOLS
    ]


def execute_tool(tool_name: str, args: dict, credentials) -> Any:
    """Ejecuta una herramienta MCP por nombre."""
    for tool in MCP_TOOLS:
        if tool["name"] == tool_name:
            return tool["handler"](args, credentials)
    raise ValueError(f"Herramienta no encontrada: {tool_name}")
