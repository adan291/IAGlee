# Tasks - Agent Architecture

## Tasks

- [x] 1. Crear BaseAgent con interfaz común (execute, plan, report, available_tasks)
  - File: `ai-workspace-manager/app/agents/base_agent.py`
  - AgentResult class para tracking de ejecución

- [x] 2. Implementar EmailAgent
  - File: `ai-workspace-manager/app/agents/email_agent.py`
  - Tasks: classify, organize, clean_newsletters, clean_spam, label_all
  - Usa steering rules para determinar acciones

- [x] 3. Implementar DriveAgent
  - File: `ai-workspace-manager/app/agents/drive_agent.py`
  - Tasks: classify, organize, find_duplicates, remove_duplicates, create_structure

- [x] 4. Implementar CommandAgent (Planner)
  - File: `ai-workspace-manager/app/agents/command_agent.py`
  - Interpreta lenguaje natural → genera plan → ejecuta agentes
  - Soporta plan_only y plan_and_execute

- [x] 5. Crear Steering Rules en YAML
  - File: `ai-workspace-manager/app/steering/rules.yaml`
  - Loader: `ai-workspace-manager/app/steering/loader.py`
  - Reglas para email y drive con límites de agentes

- [x] 6. Implementar Skills reutilizables
  - Files: `ai-workspace-manager/app/skills/`
  - clean_newsletters, organize_drive, save_invoices, remove_duplicates
  - Registry en __init__.py

- [x] 7. Implementar Hook Engine + hooks concretos
  - Engine: `ai-workspace-manager/app/hooks/hook_engine.py`
  - Hooks: on_new_email, daily_cleanup

- [x] 8. Implementar MCP Server
  - File: `ai-workspace-manager/app/mcp/server.py`
  - Herramientas: Gmail, Drive, Agentes
  - get_tools_schema() y execute_tool()

- [x] 9. Actualizar main.py con endpoints de agentes, skills, hooks, steering, MCP
  - Endpoints: /agents/*, /skills/*, /hooks/*, /steering/*, /mcp/*

- [x] 10. Actualizar frontend con panel de Agentes
  - Nuevo componente: AgentsPanel.jsx
  - Sub-secciones: Agentes, Skills, Hooks, Actividad
  - Nuevo tab en App.jsx

- [x] 11. Actualizar api.js con nuevos endpoints

- [x] 12. Crear Kiro Steering, Hooks y Specs
  - Steering: `.kiro/steering/project-standards.md`
  - Hooks: review-agent-code, validate-steering-yaml, lint-python-save
  - Specs: requirements.md, design.md, tasks.md

- [x] 13. Actualizar requirements.txt con pyyaml
