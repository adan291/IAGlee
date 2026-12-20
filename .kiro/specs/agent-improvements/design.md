# Documento de Diseño — Agent Improvements

## Resumen de Investigación

- **`frontend/src/components/AgentsPanel.jsx`**: Muestra 3 agentes (Email, Drive, Command) con formularios de tarea. Sin historial, sin logs, sin configuración.
- **`app/agents/base_agent.py`**: `BaseAgent` con `execute(task, params)` que retorna `{task, result, steps}`. Los steps son el log de ejecución.
- **`app/agents/email_agent.py`**: Tareas: classify, organize, clean_newsletters, clean_spam, label_all. Retorna steps detallados.
- **`app/agents/drive_agent.py`**: Tareas: organize, find_duplicates, delete_file, remove_duplicates.
- **`app/cache.py`**: SQLite existente. Se añadirá tabla `agent_executions`.
- **`app/main.py`**: Endpoints `/agents/email`, `/agents/drive`, `/agents/command`. Ya retornan steps.

## Panorama General

Se mejora el panel de agentes con historial persistente en SQLite, logs en tiempo real durante ejecución, configuración por agente en localStorage, tarjetas mejoradas con estado y métricas, y ejecución programada con APScheduler.

```mermaid
graph TD
    A[AgentsPanel mejorado] --> B[Tarjetas de agente mejoradas]
    A --> C[Pestaña Historial]
    A --> D[Panel de logs en tiempo real]
    B --> E[Config por agente - localStorage]
    B --> F[Estado: idle/running/error]
    B --> G[Badge ejecuciones del día]
    C --> H[GET /agents/history]
    D --> I[Steps del agente en ejecución]
    B --> J[Programar ejecución]
    J --> K[APScheduler]
```

## Arquitectura

### Backend (1 archivo nuevo, 2 modificados)

1. **`app/agent_history.py`** (nuevo) — Persistencia de historial de ejecuciones en SQLite.
2. **`app/cache.py`** (modificado) — Nueva tabla `agent_executions`.
3. **`app/main.py`** (modificado) — Endpoints de historial, logging de ejecuciones, programación.

### Frontend (1 archivo nuevo, 2 modificados)

1. **`AgentConfigModal.jsx`** (nuevo) — Modal de configuración por agente.
2. **`AgentsPanel.jsx`** (modificado) — Tarjetas mejoradas, historial, logs, programación.
3. **`styles.css`** (modificado) — Estilos de tarjetas, logs, historial.

## Componentes e Interfaces

### 1. Agent History (`app/agent_history.py`)

```python
def log_execution(agent_name: str, task: str, duration_ms: int,
                  result: str, items_processed: int, details: dict) -> int:
    """Registra una ejecución de agente. Retorna el ID."""

def get_history(limit: int = 50) -> list[dict]:
    """Retorna las últimas N ejecuciones."""
    # [{id, agent_name, task, started_at, duration_ms, result, items_processed, details}]

def get_execution_detail(execution_id: int) -> dict:
    """Retorna detalle completo de una ejecución."""

def get_today_count(agent_name: str) -> int:
    """Retorna número de ejecuciones exitosas hoy para un agente."""
```

### 2. Endpoints (`app/main.py`)

```python
# GET /agents/history?limit=50          → historial de ejecuciones
# GET /agents/history/{id}              → detalle de una ejecución
# POST /agents/{name}/schedule          → programar ejecución periódica
# DELETE /agents/{name}/schedule        → cancelar programación
# GET /agents/{name}/schedule           → ver programación activa
```

### 3. Tabla `agent_executions` (SQLite)

```sql
CREATE TABLE agent_executions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_name TEXT NOT NULL,
    task TEXT NOT NULL,
    started_at TEXT NOT NULL,
    duration_ms INTEGER,
    result TEXT NOT NULL,  -- success, error, partial
    items_processed INTEGER DEFAULT 0,
    details TEXT,          -- JSON
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
```

### 4. AgentsPanel mejorado

```jsx
// Tabs internos: "Agentes" | "Historial"
// Tarjeta de agente:
//   - Nombre + descripción + icono
//   - Estado: idle (gris), running (azul pulsante), error (rojo)
//   - Badge: "5 hoy" (ejecuciones exitosas del día)
//   - Botones: [Ejecutar] [⚙️ Config] [⏰ Programar]
//   - Barra de progreso durante ejecución
//   - Panel de logs expandible con steps en tiempo real
```

### 5. AgentConfigModal (`frontend/src/components/AgentConfigModal.jsx`)

```jsx
// Props
{
  agent: { name, tasks, config },
  open: boolean,
  onSave: (config) => void,
  onClose: () => void,
}

// Config EmailAgent: { max_emails: 10, auto_confirm: false, categories: [...] }
// Config DriveAgent: { max_files: 20, include_types: [...], exclude_types: [...] }
// Persiste en localStorage: `agent_config_${agentName}`
```

## Propiedades de Corrección

### Propiedad 1: Historial ordenado por fecha descendente
*Para cualquier* conjunto de ejecuciones, `get_history()` retorna en orden descendente por `started_at`.

### Propiedad 2: Conteo del día es correcto
*Para cualquier* conjunto de ejecuciones, `get_today_count(agent)` retorna exactamente el número de ejecuciones exitosas de hoy para ese agente.

### Propiedad 3: Config persiste round-trip
*Para cualquier* configuración válida, guardar en localStorage y leer produce un objeto equivalente.

### Propiedad 4: Ejecución programada respeta intervalo
*Para cualquier* programación con intervalo, el scheduler ejecuta la tarea en el intervalo configurado (±5s tolerancia).

## Manejo de Errores

| Situación | Comportamiento |
|-----------|---------------|
| Agente falla durante ejecución | Log con result="error", toast de error, tarjeta muestra estado error |
| SQLite no disponible | Historial no se persiste, log en consola, funcionalidad no se rompe |
| Config inválida en localStorage | Resetear a defaults, log warning |
| Scheduler falla | Log error, notificación al usuario, no reintentar automáticamente |

## Estrategia de Testing

### Tests de Propiedades
- P1: Historial ordenado (100 iteraciones)
- P2: Conteo del día (100 iteraciones)
- P3: Config round-trip (100 iteraciones)
- P4: Intervalo de scheduler (50 iteraciones)

### Tests Unitarios
- `log_execution` persiste correctamente
- `get_history` con límite
- AgentConfigModal renderiza campos por tipo de agente
- Tarjeta muestra estado correcto
- Logs se actualizan en tiempo real
