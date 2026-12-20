# Documento de Diseño — Batch Operations

## Resumen de Investigación

- **`frontend/src/components/GmailPanel.jsx`**: Lista de correos sin checkboxes. Acciones individuales por correo.
- **`frontend/src/components/DrivePanel.jsx`**: Tabla de archivos con botón eliminar individual.
- **`app/main.py`**: Endpoints individuales. No hay endpoints de operaciones en lote.
- **`app/gmail_service.py`**: `archive_email`, `delete_email`, `apply_label` — todas operan sobre un solo correo.
- **`app/agents/email_agent.py`**: `EmailAgent` procesa correos en bucle pero sin endpoint batch dedicado.
- **`frontend/src/components/ConfirmDialog.jsx`**: Ya soporta `items[]` para mostrar lista de items afectados.

## Panorama General

Se añade selección múltiple con checkboxes a las listas de correos y archivos, una barra de acciones masivas contextual, y endpoints batch en el backend que procesan múltiples items en una sola llamada. El frontend gestiona la selección y muestra progreso durante las operaciones.

```mermaid
graph TD
    A[Checkboxes en lista] --> B{¿Items seleccionados?}
    B -->|Sí| C[Barra de acciones masivas]
    B -->|No| D[Vista normal]
    C -->|Acción destructiva| E[ConfirmDialog]
    C -->|Acción segura| F[POST /batch/gmail o /batch/drive]
    E -->|Confirmar| F
    F --> G[Progreso en tiempo real]
    G --> H[Resultado con detalles]
    H -->|Errores parciales| I[Botón Reintentar fallidos]
```

## Arquitectura

### Backend (1 archivo nuevo, 1 modificado)

1. **`app/batch_service.py`** (nuevo) — Lógica de operaciones en lote para Gmail y Drive.
2. **`app/main.py`** (modificado) — Nuevos endpoints `/batch/*`.

### Frontend (1 archivo nuevo, 3 modificados)

1. **`BatchActionsBar.jsx`** (nuevo) — Barra de acciones masivas contextual.
2. **`GmailPanel.jsx`** (modificado) — Checkboxes, selección múltiple, integración batch bar.
3. **`DrivePanel.jsx`** (modificado) — Checkboxes, selección múltiple, integración batch bar.
4. **`styles.css`** (modificado) — Estilos de checkboxes, barra masiva, progreso.

## Componentes e Interfaces

### 1. Batch Service (`app/batch_service.py`)

```python
class BatchResult(BaseModel):
    """Resultado de una operación en lote."""
    total: int
    succeeded: int
    failed: int
    details: list[dict]  # [{id, action, success, error}]

def batch_gmail_action(credentials, action: str, message_ids: list[str],
                       label: str = "") -> BatchResult:
    """Ejecuta una acción sobre múltiples correos."""
    # action: "archive", "delete", "label", "mark_read"

def batch_drive_action(credentials, action: str, file_ids: list[str],
                       folder_id: str = "") -> BatchResult:
    """Ejecuta una acción sobre múltiples archivos."""
    # action: "delete", "move"
```

### 2. Endpoints (`app/main.py`)

```python
class BatchGmailRequest(BaseModel):
    action: str           # archive, delete, label, mark_read
    message_ids: list[str]
    label: str = ""
    confirmed: bool = False

class BatchDriveRequest(BaseModel):
    action: str           # delete, move
    file_ids: list[str]
    folder_id: str = ""
    confirmed: bool = False

# POST /batch/gmail   → operación masiva sobre correos
# POST /batch/drive   → operación masiva sobre archivos
```

### 3. BatchActionsBar (`frontend/src/components/BatchActionsBar.jsx`)

```jsx
// Props
{
  selectedIds: string[],
  context: "gmail" | "drive",
  onAction: (action, params) => Promise<BatchResult>,
  onClear: () => void,
  addToast: (msg, type) => void,
}

// Muestra:
// Gmail: [Archivar] [Eliminar] [Etiquetar] [Marcar leído] [Clasificar IA] | "X seleccionados" [✕ Deseleccionar]
// Drive: [Eliminar] [Mover] [Organizar IA] | "X seleccionados" [✕ Deseleccionar]
```

### 4. Selección múltiple (en GmailPanel/DrivePanel)

```jsx
const [selectedIds, setSelectedIds] = useState(new Set())
const [lastSelectedIndex, setLastSelectedIndex] = useState(-1)

const toggleSelect = (id, index, shiftKey) => {
  if (shiftKey && lastSelectedIndex >= 0) {
    // Selección de rango
    const start = Math.min(lastSelectedIndex, index)
    const end = Math.max(lastSelectedIndex, index)
    const rangeIds = items.slice(start, end + 1).map(i => i.id)
    setSelectedIds(prev => new Set([...prev, ...rangeIds]))
  } else {
    setSelectedIds(prev => {
      const next = new Set(prev)
      next.has(id) ? next.delete(id) : next.add(id)
      return next
    })
  }
  setLastSelectedIndex(index)
}

const toggleSelectAll = () => {
  if (selectedIds.size === items.length) setSelectedIds(new Set())
  else setSelectedIds(new Set(items.map(i => i.id)))
}
```

## Modelos de Datos

### BatchResult

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `total` | int | Items procesados |
| `succeeded` | int | Éxitos |
| `failed` | int | Fallos |
| `details` | list[dict] | `{id, action, success, error}` por item |

### Respuesta API

```python
# Éxito
{"status": "ok", "data": {"total": 10, "succeeded": 9, "failed": 1, "details": [...]}}

# Requiere confirmación (acciones destructivas)
{"status": "ok", "data": {"requires_confirmation": true, "count": 10, "action": "delete"}}
```

## Propiedades de Corrección

### Propiedad 1: Selección de rango incluye extremos
*Para cualquier* par de índices (start, end), la selección con Shift incluye todos los items desde start hasta end inclusive.

### Propiedad 2: Toggle selectAll es idempotente
*Para cualquier* estado de selección, selectAll seguido de selectAll resulta en ninguno seleccionado.

### Propiedad 3: BatchResult contadores consistentes
*Para cualquier* resultado batch, `succeeded + failed == total` y `len(details) == total`.

### Propiedad 4: Acciones destructivas requieren confirmación
*Para cualquier* acción de tipo "delete" con `confirmed=false`, el endpoint retorna `requires_confirmation: true` sin ejecutar.

### Propiedad 5: Operación parcial no aborta
*Para cualquier* lote donde algunos items fallan, el resultado contiene tanto éxitos como fallos (no se aborta al primer error).

## Manejo de Errores

| Situación | Comportamiento |
|-----------|---------------|
| Fallo parcial | Resultado con succeeded + failed, botón "Reintentar fallidos" |
| Correo/archivo no existe | `success: false, error: "No encontrado"` en details |
| Rate limit de Gmail API | Marcar restantes como failed, retornar resultado parcial |
| Sin selección + acción | Barra no visible, imposible ejecutar |
| Usuario no autenticado | HTTP 401 |

## Estrategia de Testing

### Tests de Propiedades
- P1: Rango incluye extremos (100 iteraciones)
- P2: Toggle selectAll idempotente (100 iteraciones)
- P3: Contadores consistentes (100 iteraciones)
- P4: Confirmación para destructivas (100 iteraciones)
- P5: No aborta en fallo parcial (100 iteraciones)

### Tests Unitarios
- `batch_gmail_action` con lista vacía
- `batch_drive_action` con archivo inexistente
- Checkbox individual toggle
- Shift+click selección de rango
- BatchActionsBar renderiza acciones correctas por contexto
