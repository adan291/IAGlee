"""Agente especializado en gestión de Gmail."""
from app.agents.base_agent import BaseAgent, AgentResult
from app.gmail_service import (
    list_emails, get_email_content, apply_label,
    archive_email, delete_email, get_or_create_label,
)
from app.ai_engine import classify_email


class EmailAgent(BaseAgent):
    """Agente que clasifica, organiza y limpia correos."""

    name = "email_agent"
    description = "Gestiona Gmail: clasifica, archiva, etiqueta y limpia correos"

    def available_tasks(self) -> list[str]:
        return ["classify", "organize", "clean_newsletters", "clean_spam", "label_all"]

    def execute(self, task: str, params: dict | None = None) -> AgentResult:
        """Ejecuta una tarea sobre Gmail."""
        params = params or {}
        handlers = {
            "classify": self._classify,
            "organize": self._organize,
            "clean_newsletters": self._clean_newsletters,
            "clean_spam": self._clean_spam,
            "label_all": self._label_all,
        }
        handler = handlers.get(task)
        if not handler:
            result = AgentResult(self.name)
            result.fail(f"Tarea desconocida: {task}")
            return result
        return handler(params)

    def _classify(self, params: dict) -> AgentResult:
        """Clasifica correos y retorna resultados sin actuar."""
        result = AgentResult(self.name)
        max_emails = params.get("max", 20)
        try:
            emails = list_emails(self.credentials, max_results=max_emails)
            for email_summary in emails:
                email = get_email_content(self.credentials, email_summary["id"])
                classification = classify_email(email["from"], email["subject"], email["body"])
                result.add_step(
                    action="classify",
                    target=email["subject"][:60],
                    result=f"{classification.get('category')} → {classification.get('action')}",
                )
            result.finish(f"Clasificados {len(emails)} correos")
        except Exception as e:
            result.fail(str(e))
        return result

    def _organize(self, params: dict) -> AgentResult:
        """Clasifica y ejecuta acciones según steering rules."""
        result = AgentResult(self.name)
        max_emails = params.get("max", 10)
        rules = self.get_rules("email_rules")
        try:
            emails = list_emails(self.credentials, max_results=max_emails)
            for email_summary in emails:
                email = get_email_content(self.credentials, email_summary["id"])
                classification = classify_email(email["from"], email["subject"], email["body"])
                action = self._apply_rules(classification, rules)
                self._execute_action(email["id"], action, classification)
                result.add_step(
                    action=action,
                    target=email["subject"][:60],
                    result=f"{classification.get('category')} → {action}",
                )
            result.finish(f"Organizados {len(emails)} correos")
        except Exception as e:
            result.fail(str(e))
        return result

    def _clean_newsletters(self, params: dict) -> AgentResult:
        """Archiva todos los newsletters."""
        result = AgentResult(self.name)
        max_emails = params.get("max", 30)
        try:
            emails = list_emails(self.credentials, max_results=max_emails)
            archived = 0
            for email_summary in emails:
                email = get_email_content(self.credentials, email_summary["id"])
                classification = classify_email(email["from"], email["subject"], email["body"])
                if classification.get("category") == "newsletter":
                    archive_email(self.credentials, email["id"])
                    archived += 1
                    result.add_step("archive", email["subject"][:60], "newsletter archivado")
            result.finish(f"Archivados {archived} newsletters de {len(emails)} correos")
        except Exception as e:
            result.fail(str(e))
        return result

    def _clean_spam(self, params: dict) -> AgentResult:
        """Elimina correos clasificados como spam.

        Si params contiene preview=True, identifica spam sin eliminar.
        """
        result = AgentResult(self.name)
        max_emails = params.get("max", 30)
        preview = params.get("preview", False)
        try:
            emails = list_emails(self.credentials, max_results=max_emails)
            deleted = 0
            for email_summary in emails:
                email = get_email_content(self.credentials, email_summary["id"])
                classification = classify_email(email["from"], email["subject"], email["body"])
                if classification.get("category") == "spam":
                    if not preview:
                        delete_email(self.credentials, email["id"])
                    deleted += 1
                    result.add_step("delete", email["subject"][:60], "spam eliminado")
            if preview:
                result.finish(f"Encontrados {deleted} spam de {len(emails)} correos (preview)")
            else:
                result.finish(f"Eliminados {deleted} spam de {len(emails)} correos")
        except Exception as e:
            result.fail(str(e))
        return result

    def _label_all(self, params: dict) -> AgentResult:
        """Clasifica y etiqueta todos los correos."""
        result = AgentResult(self.name)
        max_emails = params.get("max", 20)
        try:
            emails = list_emails(self.credentials, max_results=max_emails)
            labeled = 0
            for email_summary in emails:
                email = get_email_content(self.credentials, email_summary["id"])
                classification = classify_email(email["from"], email["subject"], email["body"])
                label_name = classification.get("label")
                if label_name:
                    label_id = get_or_create_label(self.credentials, label_name)
                    apply_label(self.credentials, email["id"], label_id)
                    labeled += 1
                    result.add_step("label", email["subject"][:60], f"etiqueta: {label_name}")
            result.finish(f"Etiquetados {labeled} de {len(emails)} correos")
        except Exception as e:
            result.fail(str(e))
        return result

    def _apply_rules(self, classification: dict, rules: list[dict]) -> str:
        """Determina la acción según las reglas de steering."""
        category = classification.get("category", "otro")
        for rule in rules:
            condition = rule.get("condition", "")
            if f"'{category}'" in condition or f'"{category}"' in condition:
                return rule.get("action", "keep")
        return classification.get("action", "keep")

    def _execute_action(self, msg_id: str, action: str, classification: dict):
        """Ejecuta una acción sobre un correo."""
        if action == "archive":
            archive_email(self.credentials, msg_id)
        elif action == "delete":
            delete_email(self.credentials, msg_id)
        elif action in ("label", "label_and_save"):
            label_name = classification.get("label")
            if label_name:
                label_id = get_or_create_label(self.credentials, label_name)
                apply_label(self.credentials, msg_id, label_id)
