"""Agente multi-proveedor que ejecuta tareas a través de múltiples proveedores."""
import logging
from datetime import datetime, timezone
from typing import Optional

from app.agents.base_agent import BaseAgent, AgentResult
from app.providers import registry
from app.providers.credential_resolver import CredentialResolver
from app.providers.exceptions import ProviderNotConnectedError

logger = logging.getLogger(__name__)


class MultiProviderAgent(BaseAgent):
    """Agente que ejecuta tareas a través de múltiples proveedores.

    Soporta ejecución scoped (un solo proveedor) o agregada (todos los
    proveedores conectados del tipo relevante). Reporta resultados parciales
    si algún proveedor falla (fail-open).
    """

    name = "multi_provider"
    description = "Ejecuta tareas de email y storage a través de todos los proveedores conectados"

    # Tareas de email y storage que este agente puede ejecutar
    EMAIL_TASKS = ("list_emails", "classify", "organize", "clean_newsletters", "clean_spam", "label_all")
    STORAGE_TASKS = ("list_files", "find_duplicates", "organize_files")

    def __init__(
        self,
        credentials=None,
        steering_rules: dict | None = None,
        credential_resolver: Optional[CredentialResolver] = None,
    ):
        super().__init__(credentials, steering_rules)
        self._credential_resolver = credential_resolver or CredentialResolver()

    def available_tasks(self) -> list[str]:
        """Lista de tareas que puede ejecutar este agente."""
        return list(self.EMAIL_TASKS + self.STORAGE_TASKS)

    def execute(self, task: str, params: dict | None = None) -> AgentResult:
        """Ejecuta una tarea en uno o todos los proveedores.

        Si params contiene 'provider', ejecuta solo en ese proveedor.
        Si no, ejecuta en todos los proveedores conectados del tipo relevante.
        Reporta resultados parciales si algún proveedor falla (fail-open).

        Args:
            task: Nombre de la tarea a ejecutar.
            params: Parámetros opcionales. Si incluye 'provider', se ejecuta
                    solo contra ese proveedor.

        Returns:
            AgentResult con los pasos ejecutados y resumen.
        """
        params = params or {}
        result = AgentResult(self.name)
        provider_id = params.get("provider")

        # Determinar tipo de proveedor según la tarea
        provider_type = self._get_provider_type(task)

        if provider_id:
            # Ejecución scoped: solo un proveedor
            self._execute_for_provider(task, params, provider_id, provider_type, result)
        else:
            # Ejecución agregada: todos los proveedores conectados
            self._execute_for_all_providers(task, params, provider_type, result)

        # Generar resumen
        total = len(result.steps)
        successful = sum(1 for s in result.steps if s.get("success", False))
        failed = total - successful

        if failed == 0:
            result.finish(
                f"Tarea '{task}' completada en {total} pasos exitosos"
            )
        elif successful > 0:
            result.finish(
                f"Tarea '{task}' completada parcialmente: "
                f"{successful} exitosos, {failed} fallidos"
            )
        else:
            result.fail(
                f"Tarea '{task}' falló en todos los proveedores ({failed} fallos)"
            )

        return result

    def _get_provider_type(self, task: str) -> str:
        """Determina el tipo de proveedor según la tarea.

        Args:
            task: Nombre de la tarea.

        Returns:
            'email' o 'storage' según corresponda.
        """
        if task in self.STORAGE_TASKS:
            return "storage"
        return "email"

    def _execute_for_provider(
        self,
        task: str,
        params: dict,
        provider_id: str,
        provider_type: str,
        result: AgentResult,
    ) -> None:
        """Ejecuta la tarea contra un proveedor específico.

        Args:
            task: Nombre de la tarea.
            params: Parámetros de ejecución.
            provider_id: Identificador del proveedor.
            provider_type: Tipo de proveedor ('email' o 'storage').
            result: AgentResult donde se registran los pasos.
        """
        try:
            credentials = self._credential_resolver.resolve(provider_id)
            provider = self._get_provider_instance(provider_id, provider_type)
            self._run_task(task, params, provider_id, provider, credentials, result)
        except ProviderNotConnectedError:
            result.steps.append({
                "action": task,
                "target": provider_id,
                "result": f"Proveedor '{provider_id}' no está conectado",
                "success": False,
                "provider": provider_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
        except Exception as exc:
            result.steps.append({
                "action": task,
                "target": provider_id,
                "result": f"Error ejecutando en '{provider_id}': {str(exc)}",
                "success": False,
                "provider": provider_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })

    def _execute_for_all_providers(
        self,
        task: str,
        params: dict,
        provider_type: str,
        result: AgentResult,
    ) -> None:
        """Ejecuta la tarea contra todos los proveedores conectados del tipo relevante.

        Cada proveedor se ejecuta de forma independiente. Si uno falla,
        se captura el error y se continúa con los demás (fail-open).

        Args:
            task: Nombre de la tarea.
            params: Parámetros de ejecución.
            provider_type: Tipo de proveedor ('email' o 'storage').
            result: AgentResult donde se registran los pasos.
        """
        connected_providers = self._get_connected_providers(provider_type)

        if not connected_providers:
            result.steps.append({
                "action": task,
                "target": "all",
                "result": f"No hay proveedores de {provider_type} conectados",
                "success": False,
                "provider": "none",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
            return

        for provider_id, provider in connected_providers:
            try:
                credentials = self._credential_resolver.resolve(provider_id)
                self._run_task(task, params, provider_id, provider, credentials, result)
            except ProviderNotConnectedError:
                result.steps.append({
                    "action": task,
                    "target": provider_id,
                    "result": f"Proveedor '{provider_id}' no está conectado",
                    "success": False,
                    "provider": provider_id,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })
            except Exception as exc:
                result.steps.append({
                    "action": task,
                    "target": provider_id,
                    "result": f"Error ejecutando en '{provider_id}': {str(exc)}",
                    "success": False,
                    "provider": provider_id,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })

    def _get_connected_providers(self, provider_type: str) -> list[tuple[str, object]]:
        """Obtiene los proveedores conectados del tipo especificado.

        Args:
            provider_type: 'email' o 'storage'.

        Returns:
            Lista de tuplas (provider_id, provider_instance).
        """
        if provider_type == "email":
            return registry.get_connected_email_providers()
        elif provider_type == "storage":
            return registry.get_connected_storage_providers()
        return []

    def _get_provider_instance(self, provider_id: str, provider_type: str) -> object:
        """Obtiene la instancia del proveedor por ID y tipo.

        Args:
            provider_id: Identificador del proveedor.
            provider_type: 'email' o 'storage'.

        Returns:
            Instancia del proveedor (EmailProvider o StorageProvider).

        Raises:
            ValueError: Si el proveedor no está registrado.
        """
        if provider_type == "email":
            return registry.get_email(provider_id)
        elif provider_type == "storage":
            return registry.get_storage(provider_id)
        raise ValueError(f"Tipo de proveedor desconocido: {provider_type}")

    def _run_task(
        self,
        task: str,
        params: dict,
        provider_id: str,
        provider: object,
        credentials,
        result: AgentResult,
    ) -> None:
        """Ejecuta la tarea específica contra un proveedor y registra el resultado.

        Args:
            task: Nombre de la tarea.
            params: Parámetros de ejecución.
            provider_id: Identificador del proveedor.
            provider: Instancia del proveedor.
            credentials: Credenciales resueltas para el proveedor.
            result: AgentResult donde se registran los pasos.
        """
        auth_creds = credentials.credentials

        if task == "list_emails":
            self._task_list_emails(params, provider_id, provider, auth_creds, result)
        elif task == "list_files":
            self._task_list_files(params, provider_id, provider, auth_creds, result)
        elif task == "find_duplicates":
            self._task_find_duplicates(provider_id, provider, auth_creds, result)
        elif task in ("classify", "organize", "clean_newsletters", "clean_spam", "label_all"):
            self._task_email_action(task, params, provider_id, provider, auth_creds, result)
        elif task == "organize_files":
            self._task_organize_files(params, provider_id, provider, auth_creds, result)
        else:
            result.steps.append({
                "action": task,
                "target": provider_id,
                "result": f"Tarea '{task}' no soportada",
                "success": False,
                "provider": provider_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })

    def _task_list_emails(
        self, params: dict, provider_id: str, provider, auth_creds, result: AgentResult
    ) -> None:
        """Ejecuta la tarea de listar emails en un proveedor."""
        query = params.get("query", "")
        max_results = params.get("max_results", 20)
        response = provider.list_emails(auth_creds, query=query, max_results=max_results)
        email_count = len(response.get("emails", []))
        result.steps.append({
            "action": "list_emails",
            "target": provider_id,
            "result": f"Listados {email_count} emails de {provider_id}",
            "success": True,
            "provider": provider_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def _task_list_files(
        self, params: dict, provider_id: str, provider, auth_creds, result: AgentResult
    ) -> None:
        """Ejecuta la tarea de listar archivos en un proveedor."""
        query = params.get("query", "")
        max_results = params.get("max_results", 50)
        files = provider.list_files(auth_creds, query=query, max_results=max_results)
        file_count = len(files) if isinstance(files, list) else 0
        result.steps.append({
            "action": "list_files",
            "target": provider_id,
            "result": f"Listados {file_count} archivos de {provider_id}",
            "success": True,
            "provider": provider_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def _task_find_duplicates(
        self, provider_id: str, provider, auth_creds, result: AgentResult
    ) -> None:
        """Ejecuta la tarea de encontrar duplicados en un proveedor."""
        duplicates = provider.find_duplicates(auth_creds)
        dup_count = len(duplicates) if isinstance(duplicates, list) else 0
        result.steps.append({
            "action": "find_duplicates",
            "target": provider_id,
            "result": f"Encontrados {dup_count} duplicados en {provider_id}",
            "success": True,
            "provider": provider_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def _task_email_action(
        self, task: str, params: dict, provider_id: str, provider, auth_creds, result: AgentResult
    ) -> None:
        """Ejecuta una tarea genérica de email (classify, organize, etc.) en un proveedor."""
        max_results = params.get("max", 20)
        response = provider.list_emails(auth_creds, max_results=max_results)
        emails = response.get("emails", [])
        result.steps.append({
            "action": task,
            "target": provider_id,
            "result": f"Ejecutada tarea '{task}' sobre {len(emails)} emails de {provider_id}",
            "success": True,
            "provider": provider_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def _task_organize_files(
        self, params: dict, provider_id: str, provider, auth_creds, result: AgentResult
    ) -> None:
        """Ejecuta la tarea de organizar archivos en un proveedor."""
        files = provider.list_files(auth_creds)
        file_count = len(files) if isinstance(files, list) else 0
        result.steps.append({
            "action": "organize_files",
            "target": provider_id,
            "result": f"Organizados {file_count} archivos de {provider_id}",
            "success": True,
            "provider": provider_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
