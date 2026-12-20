"""Interfaces abstractas para proveedores de email, storage y auth.

Todos los proveedores (Google, Microsoft, etc.) implementan estas interfaces.
Los agentes y servicios trabajan contra estas abstracciones, nunca contra
implementaciones concretas.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class EmailMessage:
    """Representación genérica de un correo electrónico."""
    id: str
    subject: str
    sender: str
    to: list[str]
    date: str
    body: str
    snippet: str = ""
    labels: list[str] = field(default_factory=list)
    attachments: list[dict] = field(default_factory=list)
    is_read: bool = True
    raw: dict = field(default_factory=dict)


@dataclass
class StorageFile:
    """Representación genérica de un archivo en la nube."""
    id: str
    name: str
    mime_type: str
    size: int = 0
    parent_id: str = ""
    created_at: str = ""
    modified_at: str = ""
    is_folder: bool = False
    raw: dict = field(default_factory=dict)


@dataclass
class AuthCredentials:
    """Credenciales genéricas de autenticación."""
    provider: str
    access_token: str
    refresh_token: str = ""
    token_uri: str = ""
    client_id: str = ""
    client_secret: str = ""
    scopes: list[str] = field(default_factory=list)
    raw: Any = None  # Objeto nativo del proveedor (google.oauth2.Credentials, msal token, etc.)


class EmailProvider(ABC):
    """Interfaz para cualquier proveedor de correo (Gmail, Outlook, Yahoo...)."""

    name: str = "base_email"

    @abstractmethod
    def list_emails(self, credentials: AuthCredentials, query: str = "",
                    max_results: int = 20, page_token: str = "") -> dict:
        """Lista correos. Retorna dict con 'emails', 'next_page_token', 'total'."""
        ...

    @abstractmethod
    def get_email(self, credentials: AuthCredentials, msg_id: str) -> EmailMessage:
        """Obtiene el contenido completo de un correo."""
        ...

    @abstractmethod
    def apply_label(self, credentials: AuthCredentials, msg_id: str, label: str) -> bool:
        """Aplica una etiqueta/carpeta a un correo."""
        ...

    @abstractmethod
    def archive_email(self, credentials: AuthCredentials, msg_id: str) -> bool:
        """Archiva un correo."""
        ...

    @abstractmethod
    def delete_email(self, credentials: AuthCredentials, msg_id: str) -> bool:
        """Elimina un correo (a papelera)."""
        ...

    @abstractmethod
    def get_or_create_label(self, credentials: AuthCredentials, label_name: str) -> str:
        """Obtiene o crea una etiqueta. Retorna el ID."""
        ...

    @abstractmethod
    def list_labels(self, credentials: AuthCredentials) -> list[dict]:
        """Lista todas las etiquetas/carpetas disponibles."""
        ...


class StorageProvider(ABC):
    """Interfaz para cualquier proveedor de almacenamiento (Drive, OneDrive, Dropbox...)."""

    name: str = "base_storage"

    @abstractmethod
    def list_files(self, credentials: AuthCredentials, query: str = "",
                   max_results: int = 50) -> list[StorageFile]:
        """Lista archivos."""
        ...

    @abstractmethod
    def move_file(self, credentials: AuthCredentials, file_id: str,
                  new_parent_id: str) -> bool:
        """Mueve un archivo a otra carpeta."""
        ...

    @abstractmethod
    def delete_file(self, credentials: AuthCredentials, file_id: str) -> bool:
        """Elimina un archivo (a papelera)."""
        ...

    @abstractmethod
    def find_duplicates(self, credentials: AuthCredentials) -> list[dict]:
        """Encuentra archivos duplicados."""
        ...

    @abstractmethod
    def get_or_create_folder(self, credentials: AuthCredentials,
                             folder_name: str, parent_id: str = "") -> str:
        """Obtiene o crea una carpeta. Retorna el ID."""
        ...

    @abstractmethod
    def create_folder(self, credentials: AuthCredentials, name: str,
                      parent_id: str = "") -> str:
        """Crea una carpeta. Retorna el ID."""
        ...


class AuthProvider(ABC):
    """Interfaz para cualquier proveedor de autenticación (Google OAuth, Microsoft MSAL...)."""

    name: str = "base_auth"

    @abstractmethod
    def get_auth_url(self) -> str:
        """Genera la URL de autorización para el usuario."""
        ...

    @abstractmethod
    def exchange_code(self, code: str) -> AuthCredentials:
        """Intercambia el código de autorización por credenciales."""
        ...

    @abstractmethod
    def refresh_credentials(self, credentials: AuthCredentials) -> AuthCredentials:
        """Refresca credenciales expiradas."""
        ...

    @abstractmethod
    def get_scopes(self) -> list[str]:
        """Retorna los scopes necesarios para este proveedor."""
        ...
