# Design - Agent Architecture

## Architecture Overview

```
┌─────────────────────────────────────────────────┐
│                   Frontend (React)               │
│  ┌──────┐ ┌──────┐ ┌──────┐ ┌───────────────┐  │
│  │Gmail │ │Drive │ │Agents│ │ Command Bar    │  │
│  │Panel │ │Panel │ │Panel │ │ (NL Interface) │  │
│  └──────┘ └──────┘ └──────┘ └───────────────┘  │
└─────────────────────┬───────────────────────────┘
                      │ REST API
┌─────────────────────┴───────────────────────────┐
│                FastAPI Backend                    │
│                                                  │
│  ┌──────────────────────────────────────────┐   │
│  │           Command Agent (Planner)         │   │
│  │  Interpreta NL → Plan → Ejecuta agentes  │   │
│  └──────────┬──────────────┬────────────────┘   │
│             │              │                     │
│  ┌──────────▼──┐  ┌───────▼────────┐           │
│  │ Email Agent │  │  Drive Agent   │           │
│  │ - classify  │  │ - classify     │           │
│  │ - organize  │  │ - organize     │           │
│  │ - clean     │  │ - deduplicate  │           │
│  └──────┬──────┘  └───────┬────────┘           │
│         │                 │                     │
│  ┌──────▼─────────────────▼────────┐           │
│  │         Skills Layer             │           │
│  │ clean_newsletters │ organize_drive│           │
│  │ save_invoices    │ remove_dupes  │           │
│  └──────┬─────────────────┬────────┘           │
│         │                 │                     │
│  ┌──────▼─────────────────▼────────┐           │
│  │      Steering Rules (YAML)       │           │
│  │ email_rules │ drive_rules        │           │
│  └──────┬─────────────────┬────────┘           │
│         │                 │                     │
│  ┌──────▼──┐  ┌───────────▼────────┐           │
│  │ Gmail   │  │  Drive Service     │           │
│  │ Service │  │                    │           │
│  └─────────┘  └────────────────────┘           │
│                                                  │
│  ┌──────────────────────────────────────────┐   │
│  │           MCP Server (optional)           │   │
│  │  Expone tools via Model Context Protocol  │   │
│  └──────────────────────────────────────────┘   │
│                                                  │
│  ┌──────────────────────────────────────────┐   │
│  │           Hooks Engine                    │   │
│  │  on_new_email │ daily_cleanup │ weekly    │   │
│  └──────────────────────────────────────────┘   │
└─────────────────────────────────────────────────┘
```

## File Structure

```
ai-workspace-manager/app/
├── agents/
│   ├── __init__.py
│   ├── base_agent.py        # Clase base para agentes
│   ├── email_agent.py       # Agente de Gmail
│   ├── drive_agent.py       # Agente de Drive
│   └── command_agent.py     # Planner / orquestador
├── skills/
│   ├── __init__.py
│   ├── clean_newsletters.py
│   ├── organize_drive.py
│   ├── save_invoices.py
│   └── remove_duplicates.py
├── hooks/
│   ├── __init__.py
│   ├── hook_engine.py       # Motor de hooks
│   ├── on_new_email.py
│   └── daily_cleanup.py
├── steering/
│   ├── rules.yaml           # Reglas de comportamiento
│   └── loader.py            # Cargador de reglas
├── mcp/
│   ├── __init__.py
│   └── server.py            # MCP server
├── ai_engine.py             # (existente, mejorado)
├── auth.py                  # (existente)
├── config.py                # (existente)
├── drive_service.py         # (existente)
├── gmail_service.py         # (existente)
└── main.py                  # (existente, ampliado)
```

## Key Design Decisions

1. **BaseAgent pattern**: Todos los agentes heredan de BaseAgent con interfaz común (execute, plan, report)
2. **Steering via YAML**: Reglas declarativas que los agentes consultan antes de actuar
3. **Skills como funciones puras**: Cada skill es una función que recibe credenciales y parámetros, retorna resultado
4. **Hooks como event handlers**: El hook engine registra handlers y los ejecuta cuando ocurre el evento
5. **MCP opcional**: Se puede activar/desactivar sin afectar el resto del sistema
