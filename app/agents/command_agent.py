"""Agente planificador que interpreta comandos y orquesta otros agentes."""
import json
from app.agents.base_agent import BaseAgent, AgentResult
from app.agents.email_agent import EmailAgent
from app.agents.drive_agent import DriveAgent
from app.ai_engine import _ask_ai

PLANNER_PROMPT = """Eres un planificador de tareas para Google Workspace.
El usuario da una instrucción en lenguaje natural. Genera un plan JSON con:
- "steps": lista de pasos, cada uno con:
  - "agent": "email_agent" o "drive_agent"
  - "task": tarea del agente (ver lista abajo)
  - "params": parámetros opcionales
  - "description": descripción del paso en español

Tareas de email_agent: classify, organize, clean_newsletters, clean_spam, label_all
Tareas de drive_agent: classify, organize, find_duplicates, remove_duplicates, create_structure

Responde SOLO con JSON válido.

Instrucción: {instruction}
"""


class CommandAgent(BaseAgent):
    """Agente planificador que descompone instrucciones en pasos."""

    name = "command_agent"
    description = "Interpreta lenguaje natural y orquesta agentes especializados"

    def available_tasks(self) -> list[str]:
        return ["plan_and_execute", "plan_only"]

    def execute(self, task: str, params: dict | None = None) -> AgentResult:
        params = params or {}
        if task == "plan_only":
            return self._plan(params)
        return self._plan_and_execute(params)

    def _generate_plan(self, instruction: str) -> dict:
        """Genera un plan de ejecución a partir de una instrucción."""
        prompt = PLANNER_PROMPT.format(instruction=instruction)
        return _ask_ai(prompt)

    def _get_agent(self, agent_name: str) -> BaseAgent | None:
        """Obtiene una instancia del agente solicitado."""
        agents = {
            "email_agent": EmailAgent,
            "drive_agent": DriveAgent,
        }
        agent_class = agents.get(agent_name)
        if agent_class:
            return agent_class(self.credentials, self.steering_rules)
        return None

    def _plan(self, params: dict) -> AgentResult:
        """Solo genera el plan sin ejecutar."""
        result = AgentResult(self.name)
        instruction = params.get("instruction", "")
        if not instruction:
            result.fail("Se requiere una instrucción")
            return result
        try:
            plan = self._generate_plan(instruction)
            for step in plan.get("steps", []):
                result.add_step(
                    action="plan",
                    target=f"{step.get('agent')}.{step.get('task')}",
                    result=step.get("description", ""),
                )
            result.finish(f"Plan generado con {len(plan.get('steps', []))} pasos")
        except Exception as e:
            result.fail(str(e))
        return result

    def _plan_and_execute(self, params: dict) -> AgentResult:
        """Genera plan y ejecuta cada paso."""
        result = AgentResult(self.name)
        instruction = params.get("instruction", "")
        if not instruction:
            result.fail("Se requiere una instrucción")
            return result
        try:
            plan = self._generate_plan(instruction)
            steps = plan.get("steps", [])
            result.add_step("plan", "planner", f"Plan generado: {len(steps)} pasos")

            for i, step in enumerate(steps):
                agent = self._get_agent(step.get("agent", ""))
                if not agent:
                    result.add_step("skip", step.get("agent", "?"), "agente no encontrado", False)
                    continue
                task = step.get("task", "")
                step_params = step.get("params", {})
                agent_result = agent.execute(task, step_params)
                result.add_step(
                    action=f"execute:{agent.name}.{task}",
                    target=step.get("description", f"paso {i+1}"),
                    result=agent_result.summary,
                    success=agent_result.status == "completed",
                )

            completed = sum(1 for s in result.steps if s["success"])
            result.finish(f"Ejecutados {completed}/{len(steps)} pasos del plan")
        except Exception as e:
            result.fail(str(e))
        return result
