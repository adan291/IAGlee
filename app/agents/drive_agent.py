"""Agente especializado en gestión de Google Drive."""
from app.agents.base_agent import BaseAgent, AgentResult
from app.drive_service import (
    list_files, move_file, delete_file,
    find_duplicates, get_or_create_folder,
)
from app.ai_engine import classify_file


class DriveAgent(BaseAgent):
    """Agente que organiza, clasifica y limpia Google Drive."""

    name = "drive_agent"
    description = "Gestiona Drive: organiza archivos, detecta duplicados, crea estructura"

    def available_tasks(self) -> list[str]:
        return ["classify", "organize", "find_duplicates", "remove_duplicates", "create_structure"]

    def execute(self, task: str, params: dict | None = None) -> AgentResult:
        """Ejecuta una tarea sobre Drive."""
        params = params or {}
        handlers = {
            "classify": self._classify,
            "organize": self._organize,
            "find_duplicates": self._find_duplicates,
            "remove_duplicates": self._remove_duplicates,
            "create_structure": self._create_structure,
        }
        handler = handlers.get(task)
        if not handler:
            result = AgentResult(self.name)
            result.fail(f"Tarea desconocida: {task}")
            return result
        return handler(params)

    def _classify(self, params: dict) -> AgentResult:
        """Clasifica archivos sin moverlos."""
        result = AgentResult(self.name)
        max_files = params.get("max", 50)
        try:
            files = list_files(self.credentials, max_results=max_files)
            for f in files:
                if f["mimeType"] == "application/vnd.google-apps.folder":
                    continue
                classification = classify_file(f["name"], f["mimeType"], f.get("size", "unknown"))
                result.add_step(
                    action="classify",
                    target=f["name"],
                    result=f"{classification.get('category')} → {classification.get('suggested_folder')}",
                )
            result.finish(f"Clasificados {len(result.steps)} archivos")
        except Exception as e:
            result.fail(str(e))
        return result

    def _organize(self, params: dict) -> AgentResult:
        """Clasifica y mueve archivos según steering rules."""
        result = AgentResult(self.name)
        max_files = params.get("max", 20)
        rules = self.get_rules("drive_rules")
        try:
            files = list_files(self.credentials, max_results=max_files)
            moved = 0
            for f in files:
                if f["mimeType"] == "application/vnd.google-apps.folder":
                    continue
                classification = classify_file(f["name"], f["mimeType"], f.get("size", "unknown"))
                folder = self._get_folder_from_rules(classification, rules)
                if folder:
                    folder_id = get_or_create_folder(self.credentials, folder)
                    move_file(self.credentials, f["id"], folder_id)
                    moved += 1
                    result.add_step("move", f["name"], f"movido a {folder}")
            result.finish(f"Organizados {moved} de {len(files)} archivos")
        except Exception as e:
            result.fail(str(e))
        return result

    def _find_duplicates(self, params: dict) -> AgentResult:
        """Encuentra archivos duplicados."""
        result = AgentResult(self.name)
        try:
            dupes = find_duplicates(self.credentials)
            for name, items in dupes.items():
                result.add_step("duplicate", name, f"{len(items)} copias encontradas")
            total = sum(len(v) - 1 for v in dupes.values())
            result.finish(f"Encontrados {total} duplicados en {len(dupes)} grupos")
        except Exception as e:
            result.fail(str(e))
        return result

    def _remove_duplicates(self, params: dict) -> AgentResult:
        """Elimina archivos duplicados (mantiene el más reciente).

        Si params contiene preview=True, identifica duplicados sin eliminar.
        """
        result = AgentResult(self.name)
        preview = params.get("preview", False)
        try:
            dupes = find_duplicates(self.credentials)
            removed = 0
            for name, items in dupes.items():
                sorted_items = sorted(items, key=lambda x: x.get("modifiedTime", ""), reverse=True)
                for item in sorted_items[1:]:  # Mantener el primero (más reciente)
                    if not preview:
                        delete_file(self.credentials, item["id"])
                    removed += 1
                    result.add_step("delete_duplicate", name, f"eliminado (mantenido más reciente)")
            if preview:
                result.finish(f"Encontrados {removed} duplicados (preview)")
            else:
                result.finish(f"Eliminados {removed} duplicados")
        except Exception as e:
            result.fail(str(e))
        return result

    def _create_structure(self, params: dict) -> AgentResult:
        """Crea estructura de carpetas base."""
        result = AgentResult(self.name)
        folders = params.get("folders", [
            "Documentos", "Imágenes", "Videos", "Código",
            "Presentaciones", "Hojas de Cálculo", "Facturas",
        ])
        try:
            for folder_name in folders:
                get_or_create_folder(self.credentials, folder_name)
                result.add_step("create_folder", folder_name, "carpeta creada/verificada")
            result.finish(f"Estructura creada con {len(folders)} carpetas")
        except Exception as e:
            result.fail(str(e))
        return result

    def _get_folder_from_rules(self, classification: dict, rules: list[dict]) -> str | None:
        """Determina la carpeta destino según reglas de steering."""
        category = classification.get("category", "otro")
        for rule in rules:
            if not isinstance(rule, dict):
                continue
            condition = rule.get("condition", "")
            if f"'{category}'" in condition or f'"{category}"' in condition:
                return rule.get("folder")
        return classification.get("suggested_folder")
