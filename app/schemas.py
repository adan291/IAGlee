"""Modelos Pydantic compartidos entre routers."""
from dataclasses import dataclass
from typing import Optional

from pydantic import BaseModel, Field


class CommandRequest(BaseModel):
    instruction: str


class AgentTaskRequest(BaseModel):
    task: str
    params: dict | None = None
    confirmed: bool = False


class SkillRequest(BaseModel):
    skill_name: str
    params: dict | None = None


class MCPToolRequest(BaseModel):
    tool_name: str
    arguments: dict | None = None


class QuickActionRequest(BaseModel):
    max_emails: int = 20


class CustomActionRequest(BaseModel):
    prompt: str
    action_type: str
    max_emails: int = 20


class ExecutePlanRequest(BaseModel):
    plan: dict
    excluded_ids: list[str] = []


class DriveRenameRequest(BaseModel):
    file_id: str
    new_name: str


class DriveCopyRequest(BaseModel):
    file_id: str
    new_name: str | None = None


class DriveOrganizeRequest(BaseModel):
    """Organización por tipo y fecha. dry_run=True solo devuelve el plan."""
    # Se interpola en la consulta de Drive: solo IDs válidos o "root"
    folder_id: str = Field(default="root", pattern=r"^[A-Za-z0-9_-]{1,128}$")
    dry_run: bool = True
    only_media: bool = False
    exclude_ids: list[str] = Field(default_factory=list, max_length=10000)


class DriveMoveRequest(BaseModel):
    file_id: str
    new_parent_id: str


class DriveCreateFolderRequest(BaseModel):
    name: str
    parent_id: str | None = None


class SwitchProviderRequest(BaseModel):
    email: str | None = None
    storage: str | None = None
    auth: str | None = None


# --- Response Data Models (Multi-Provider) ---


@dataclass
class EmailResponse:
    """Respuesta de email con atribución de proveedor."""

    id: str
    subject: str
    sender: str
    to: list[str]
    date: str
    snippet: str
    labels: list[str]
    is_read: bool
    provider: str  # "google" o "microsoft"


@dataclass
class FileResponse:
    """Respuesta de archivo con atribución de proveedor."""

    id: str
    name: str
    mime_type: str
    size: int
    modified_at: str
    is_folder: bool
    provider: str  # "google" o "microsoft"


@dataclass
class ConnectionStatusResponse:
    """Estado de conexión para un proveedor individual."""

    provider_id: str
    provider_name: str
    connected: bool
    last_verified: Optional[str]  # ISO timestamp
    requires_reauth: bool


@dataclass
class AgentStepResult:
    """Resultado de un paso del agente con atribución de proveedor."""

    action: str
    target: str
    result: str
    success: bool
    provider: str  # proveedor contra el que se ejecutó este paso
    timestamp: str
