# Documento de Diseño — AI Quick Actions

## Resumen de Investigación

Se analizó el código fuente completo del proyecto para informar las decisiones de diseño:

- **`app/main.py`**: Ya tiene rate limiting con `slowapi` (15/min), flujo de confirmación para tareas destructivas (`DESTRUCTIVE_TASKS`), y endpoints de agentes con preview. El patrón `_needs_confirmation()` se reutilizará.
- **`app/ai_engine.py`**: Motor dual Gemini+Ollama con `_ask_ai()`, `RateLimitError`, y fallback automático. Los prompts existentes (`CLASSIFY_EMAIL_PROMPT`) retornan JSON con `category`, `action`, `label`. Se añadirán nuevos prompts para limpieza y auto-etiquetado.
- **`app/gmail_service.py`**: Funciones `list_emails`, `get_email_content`, `apply_label`, `archive_email`, `delete_email`, `get_or_create_label`. Todas con error handling contextual via `_handle_google_error`.
- **`app/agents/email_agent.py`**: `EmailAgent` hereda de `BaseAgent`, tiene tareas `classify`, `organize`, `clean_newsletters`, `clean_spam`, `label_all`. El patrón `preview` ya existe en `_clean_spam`.
- **`frontend/src/api.js`**: Wrapper `request()` que extrae `json.data`. Se añadirán funciones para los nuevos endpoints de quick actions.
- **`frontend/src/components/GmailPanel.jsx`**: Toolbar con búsqueda, refresh, "Organizar", "Spam". La barra de quick actions se insertará entre el toolbar y los filtros de categoría.
- **`frontend/src/components/ConfirmDialog.jsx`**: Props `{open, title, itemCount, items, onConfirm, onCancel}`. Se reutilizará para confirmación de acciones destructivas.
- **`frontend/src/styles.css`**: Sistema de diseño con variables CSS (`--surface`, `--primary`, `--border`, etc.), clases `.btn`, `.badge`, `.filter-bar`. Los estilos de quick actions seguirán este sistema.

## Panorama General

Este diseño añade una barra de acciones rápidas con IA al panel de Gmail, con tres acciones predefinidas (Limpiar, Auto-etiquetar, Organizar) y soporte para acciones personalizadas del usuario. Todas las acciones siguen un flujo de vista previa → confirmación → ejecución. El backend expone nuevos endpoints dedicados que reutilizan el motor de IA existente con prompts especializados.

```mermaid
graph TD
    subgraph "Frontend - GmailPanel"
        A[QuickActionsBar] -->|click| B{¿Acción predefinida?}
        B -->|Sí| C[Llamar endpoint dedicado]
        B -->|No - personalizada| D[Enviar prompt custom]
        C --> E[ActionPreviewDialog]
        D --> E
        E -->|Confirmar| F[Ejecutar acciones]
        E -->|Cancelar| G[Descartar plan]
        E -->|Excluir correos| H[Modificar plan]
        H --> F
    end

    subgraph "Backend - FastAPI"
        C --> I[/quick-actions/clean]
        C --> J[/quick-actions/auto-label]
        C --> K[/quick-actions/organize]
        D --> L[/quick-actions/custom]
        I --> M[Motor IA - prompt limpieza]
        J --> M
        K --> M
        L --> M
        M --> N[Gmail Service]
        F --> O[/quick-actions/execute]
        O --> N
    end
```

## Arquitectura

La implementación se organiza en dos capas principales:

### Backend (3 archivos modificados, 1 nuevo)

1. **`app/quick_actions.py`** (nuevo) — Módulo con la lógica de negocio de acciones rápidas: prompts de IA, generación de planes, ejecución de planes. Separa la lógica de los endpoints.
2. **`app/main.py`** (modificado) — Nuevos endpoints REST bajo `/quick-actions/` que delegan a `quick_actions.py`.
3. **`app/ai_engine.py`** (modificado) — Nuevos prompts especializados para limpieza y auto-etiquetado. Nueva función `analyze_emails_for_action()`.

### Frontend (2 archivos nuevos, 2 modificados)

1. **`QuickActionsBar.jsx`** (nuevo) — Barra de botones de acciones rápidas con soporte para acciones personalizadas.
2. **`ActionPreviewDialog.jsx`** (nuevo) — Diálogo de vista previa que muestra el plan antes de ejecutar, con opción de excluir correos individuales.
3. **`GmailPanel.jsx`** (modificado) — Integra `QuickActionsBar` entre el toolbar y los filtros.
4. **`api.js`** (modificado) — Nuevas funciones para los endpoints de quick actions.

### Flujo de datos

El flujo sigue un patrón de dos fases consistente con el sistema existente:

1. **Fase de análisis** (preview): El usuario pulsa un botón → el backend analiza correos con IA → retorna un plan sin ejecutar.
2. **Fase de ejecución** (confirm): El usuario revisa el plan → confirma (opcionalmente excluyendo correos) → el backend ejecuta las acciones del plan.

El procesamiento por lotes respeta el límite de 15 req/min de Gemini. El backend procesa correos secuencialmente y, si alcanza el rate limit, marca los restantes como `skipped` en el resultado parcial.

## Componentes e Interfaces

### 1. Módulo de Quick Actions (`app/quick_actions.py`)

```python
from pydantic import BaseModel

class QuickActionPlan(BaseModel):
    """Plan de acciones generado por IA antes de ejecutar."""
    action_type: str          # "clean", "auto_label", "organize", "custom"
    items: list[dict]         # [{id, subject, from, action, label, reason}]
    summary: dict             # {total, to_archive, to_delete, to_label}

class QuickActionResult(BaseModel):
    """Resultado de la ejecución de un plan."""
    processed: int
    succeeded: int
    failed: int
    skipped: int
    details: list[dict]       # [{id, subject, action, success, error}]

def generate_clean_plan(credentials, max_emails: int = 20) -> QuickActionPlan:
    """Analiza correos y genera plan de limpieza (archivar promos, eliminar spam)."""

def generate_label_plan(credentials, max_emails: int = 20) -> QuickActionPlan:
    """Analiza correos y genera plan de auto-etiquetado con categorías semánticas."""

def generate_organize_plan(credentials, max_emails: int = 20) -> QuickActionPlan:
    """Analiza correos y genera plan de organización completo."""

def generate_custom_plan(credentials, prompt: str, action_type: str,
                         max_emails: int = 20) -> QuickActionPlan:
    """Ejecuta un prompt personalizado del usuario sobre los correos."""

def execute_plan(credentials, plan: QuickActionPlan,
                 excluded_ids: list[str] | None = None) -> QuickActionResult:
    """Ejecuta un plan de acciones, excluyendo los IDs indicados."""
```

### 2. Nuevos Endpoints (`app/main.py`)

```python
class QuickActionRequest(BaseModel):
    max_emails: int = 20

class CustomActionRequest(BaseModel):
    prompt: str
    action_type: str          # "label", "archive", "delete", "classify"
    max_emails: int = 20

class ExecutePlanRequest(BaseModel):
    plan: dict                # QuickActionPlan serializado
    excluded_ids: list[str] = []

# POST /quick-actions/clean      → genera plan de limpieza
# POST /quick-actions/auto-label  → genera plan de auto-etiquetado
# POST /quick-actions/organize    → genera plan de organización
# POST /quick-actions/custom      → genera plan con prompt personalizado
# POST /quick-actions/execute     → ejecuta un plan confirmado
```

Todos los endpoints de generación tienen `@limiter.limit("15/minute")` y retornan:

```python
{
    "status": "ok",
    "data": {
        "action_type": "clean",
        "items": [...],
        "summary": {"total": 20, "to_archive": 8, "to_delete": 3, "to_label": 0}
    }
}
```

### 3. Nuevos Prompts de IA (`app/ai_engine.py`)

```python
CLEAN_EMAILS_PROMPT = """Analiza estos correos y determina cuáles deben limpiarse.
Para cada correo, decide: "archive" (promociones antiguas, newsletters),
"delete" (spam, basura), o "keep" (importante, personal, trabajo).

Responde con un JSON array. Cada elemento:
{{"id": "...", "action": "archive|delete|keep", "reason": "motivo breve"}}

Correos:
{emails_json}
"""

AUTO_LABEL_PROMPT = """Analiza estos correos y sugiere etiquetas semánticas.
Usa categorías como: Facturas, Trabajo, Personal, Compras, Viajes,
Suscripciones, Bancos, Gobierno, Salud, u otras que sean apropiadas.

Responde con un JSON array. Cada elemento:
{{"id": "...", "label": "NombreEtiqueta", "confidence": 0.0-1.0}}

Correos:
{emails_json}
"""

CUSTOM_ACTION_PROMPT = """Eres un asistente de gestión de correo.
El usuario quiere: {user_prompt}

Analiza estos correos y responde con un JSON array.
Cada elemento: {{"id": "...", "action": "{action_type}", "reason": "motivo"}}
Si action_type es "label", incluye también "label": "NombreEtiqueta".

Correos:
{emails_json}
"""

def analyze_emails_batch(emails_data: list[dict], prompt_template: str,
                         **kwargs) -> list[dict]:
    """Envía un lote de correos al Motor IA y retorna las acciones sugeridas."""
```

Los prompts envían múltiples correos en un solo request para minimizar llamadas a la API. Cada correo se resume como `{id, from, subject, snippet}` para no exceder el contexto.

### 4. QuickActionsBar (`frontend/src/components/QuickActionsBar.jsx`)

```jsx
// Props
{
  onActionComplete: () => void,  // callback para refrescar lista de correos
  addToast: (msg, type) => void, // sistema de notificaciones existente
}

// Estado interno
{
  loading: { [actionId]: boolean },     // estado de carga por acción
  customActions: CustomAction[],         // acciones personalizadas del usuario
  showCreateForm: boolean,               // formulario de nueva acción
  previewData: QuickActionPlan | null,   // plan para mostrar en preview
  showPreview: boolean,                  // visibilidad del diálogo de preview
}
```

Acciones predefinidas:
- 🧹 Limpiar → `POST /quick-actions/clean`
- 🏷️ Auto-etiquetar → `POST /quick-actions/auto-label`
- 📂 Organizar → `POST /quick-actions/organize`
- ➕ Nueva acción → abre formulario de creación

### 5. ActionPreviewDialog (`frontend/src/components/ActionPreviewDialog.jsx`)

```jsx
// Props
{
  open: boolean,
  title: string,
  plan: QuickActionPlan,              // plan generado por el backend
  onConfirm: (excludedIds) => void,   // ejecutar con exclusiones
  onCancel: () => void,
  loading: boolean,                    // estado de ejecución
}

// Funcionalidad
// - Muestra correos agrupados por acción (archivar, eliminar, etiquetar)
// - Checkbox por correo para excluir del plan
// - Resumen con contadores (total, archivar, eliminar, etiquetar)
// - Indicador de progreso durante ejecución
// - Botón confirmar usa ConfirmDialog para acciones con eliminación
```

### 6. Almacenamiento de Acciones Personalizadas (localStorage)

```javascript
// Clave: "quick_actions_custom"
// Valor: JSON array
[
  {
    "id": "uuid-generado",
    "name": "Compras Amazon",
    "icon": "🛒",
    "prompt": "Encuentra correos de Amazon y etiquétalos como Compras",
    "actionType": "label",    // "label" | "archive" | "delete" | "classify"
    "createdAt": "2024-01-15T..."
  }
]
```

## Modelos de Datos

### QuickActionPlan (Backend)

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `action_type` | `str` | Tipo: `"clean"`, `"auto_label"`, `"organize"`, `"custom"` |
| `items` | `list[dict]` | Lista de correos con acción sugerida |
| `items[].id` | `str` | ID del mensaje en Gmail |
| `items[].subject` | `str` | Asunto del correo |
| `items[].from` | `str` | Remitente |
| `items[].action` | `str` | Acción sugerida: `"archive"`, `"delete"`, `"label"`, `"keep"` |
| `items[].label` | `str \| None` | Etiqueta a aplicar (si action es `"label"`) |
| `items[].reason` | `str` | Motivo de la acción sugerida |
| `summary` | `dict` | Resumen: `{total, to_archive, to_delete, to_label, to_keep}` |

### QuickActionResult (Backend)

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `processed` | `int` | Total de correos procesados |
| `succeeded` | `int` | Acciones ejecutadas con éxito |
| `failed` | `int` | Acciones que fallaron |
| `skipped` | `int` | Correos excluidos o saltados por rate limit |
| `details` | `list[dict]` | Detalle por correo: `{id, subject, action, success, error}` |

### CustomAction (Frontend - localStorage)

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `id` | `string` | UUID generado en el cliente |
| `name` | `string` | Nombre visible del botón |
| `icon` | `string` | Emoji del botón |
| `prompt` | `string` | Prompt de IA personalizado (mín. 10 caracteres) |
| `actionType` | `string` | `"label"`, `"archive"`, `"delete"`, `"classify"` |
| `createdAt` | `string` | Timestamp ISO de creación |

### Respuestas API

```python
# Generación de plan (preview)
{
    "status": "ok",
    "data": {
        "action_type": "clean",
        "items": [
            {"id": "msg1", "subject": "Oferta 50%", "from": "promo@tienda.com",
             "action": "archive", "label": null, "reason": "promoción antigua"},
        ],
        "summary": {"total": 20, "to_archive": 8, "to_delete": 3, "to_label": 0, "to_keep": 9}
    }
}

# Ejecución de plan
{
    "status": "ok",
    "data": {
        "processed": 11,
        "succeeded": 10,
        "failed": 1,
        "skipped": 0,
        "details": [
            {"id": "msg1", "subject": "Oferta 50%", "action": "archive", "success": true, "error": null},
            {"id": "msg5", "subject": "Error", "action": "delete", "success": false, "error": "Gmail API error"},
        ]
    }
}

# Error de IA no disponible
{
    "status": "error",
    "detail": "No hay provider de IA disponible. Configura GEMINI_API_KEY o inicia Ollama.",
    "code": "AI_UNAVAILABLE"
}
```

### Validación de Acciones Personalizadas

| Campo | Regla | Error |
|-------|-------|-------|
| `name` | No vacío, máx 50 caracteres | "El nombre es obligatorio" |
| `prompt` | Mín 10 caracteres | "El prompt debe tener al menos 10 caracteres" |
| `actionType` | Uno de `["label", "archive", "delete", "classify"]` | "Tipo de acción inválido" |
| `icon` | No vacío, 1-2 caracteres (emoji) | Se usa "⚡" por defecto |



## Propiedades de Corrección

*Una propiedad es una característica o comportamiento que debe cumplirse en todas las ejecuciones válidas de un sistema — esencialmente, una declaración formal sobre lo que el sistema debe hacer. Las propiedades sirven como puente entre especificaciones legibles por humanos y garantías de corrección verificables por máquina.*

### Propiedad 1: Los planes generados contienen acciones válidas

*Para cualquier* tipo de acción rápida (clean, auto_label, organize, custom) y cualquier lista de correos con id, subject, from y snippet, el plan generado debe contener únicamente items con `action` en `["archive", "delete", "label", "keep"]`, un `reason` no vacío, y el `id` debe corresponder a uno de los correos de entrada.

**Valida: Requisitos 1.1, 2.1, 3.1, 4.3**

### Propiedad 2: La ejecución de un plan aplica la acción correcta por tipo

*Para cualquier* plan válido con items de distintos tipos de acción, `execute_plan` debe invocar `archive_email` para items con action `"archive"`, `delete_email` para `"delete"`, `get_or_create_label` + `apply_label` para `"label"`, y no hacer nada para `"keep"`.

**Valida: Requisitos 1.3, 2.3, 3.3**

### Propiedad 3: La exclusión de correos se respeta en la ejecución

*Para cualquier* plan válido y cualquier subconjunto de IDs excluidos, `execute_plan` con `excluded_ids` debe procesar únicamente los items cuyo `id` no está en el conjunto de exclusión. El campo `skipped` del resultado debe ser igual al número de IDs excluidos que estaban en el plan.

**Valida: Requisito 3.6**

### Propiedad 4: Los contadores del resultado son consistentes

*Para cualquier* resultado de ejecución de plan, la suma `succeeded + failed + skipped` debe ser igual a `processed`, y la longitud de `details` debe ser igual a `processed`.

**Valida: Requisitos 1.4, 6.2**

### Propiedad 5: Validación de acciones personalizadas

*Para cualquier* string como nombre, cualquier string como prompt y cualquier string como actionType, la validación de una acción personalizada debe aceptar si y solo si: el nombre no está vacío (después de trim), el prompt tiene al menos 10 caracteres, y el actionType es uno de `["label", "archive", "delete", "classify"]`.

**Valida: Requisito 4.2**

### Propiedad 6: Persistencia round-trip de acciones personalizadas en localStorage

*Para cualquier* acción personalizada válida, guardarla en localStorage y luego leerla debe producir un objeto equivalente con los mismos campos (name, icon, prompt, actionType).

**Valida: Requisitos 4.2, 4.4**

### Propiedad 7: Eliminación de acciones personalizadas

*Para cualquier* lista de acciones personalizadas en localStorage y cualquier ID válido de esa lista, eliminar la acción con ese ID debe resultar en una lista que no contiene ningún elemento con ese ID, y todos los demás elementos deben permanecer intactos.

**Valida: Requisito 4.5**

### Propiedad 8: Respuestas malformadas de IA se omiten sin romper el plan

*Para cualquier* respuesta de IA que contenga una mezcla de items válidos e inválidos (sin campo `action`, sin campo `id`, o con tipos incorrectos), el generador de plan debe incluir solo los items válidos y omitir los inválidos, sin lanzar excepción.

**Valida: Requisitos 2.6, 4.6**

### Propiedad 9: Estado de carga independiente por botón

*Para cualquier* conjunto de acciones rápidas donde exactamente una está en estado de carga, solo el botón de esa acción debe estar deshabilitado; todos los demás botones deben permanecer habilitados.

**Valida: Requisitos 5.2, 5.3**

### Propiedad 10: El resumen del plan refleja los contadores correctos

*Para cualquier* plan generado, `summary.total` debe ser igual a la longitud de `items`, `summary.to_archive` debe ser igual al número de items con action `"archive"`, `summary.to_delete` al número con `"delete"`, `summary.to_label` al número con `"label"`, y `summary.to_keep` al número con `"keep"`.

**Valida: Requisitos 1.2, 1.4, 3.2**

## Manejo de Errores

### Errores de IA

| Situación | Código | Comportamiento |
|-----------|--------|---------------|
| Gemini y Ollama inaccesibles | `AI_UNAVAILABLE` | HTTP 503, mensaje descriptivo, no se genera plan |
| Rate limit de Gemini (429) | `RATE_LIMITED` | HTTP 429, incluye `retry_after` en segundos |
| Respuesta IA con JSON inválido | — | Se omiten los items malformados, se registra en log, el plan contiene solo items válidos |
| Respuesta IA vacía | — | Plan con `items: []` y `summary` con todos los contadores en 0 |

### Errores de Ejecución

| Situación | Comportamiento |
|-----------|---------------|
| Fallo parcial (algunos correos fallan) | Resultado parcial con `succeeded`, `failed`, `skipped`. Cada item en `details` indica `success: true/false` y `error` |
| Correo ya no existe | `success: false`, `error: "Correo no encontrado"` en el detalle |
| Rate limit de Gmail API durante ejecución | Se marcan los restantes como `skipped`, se retorna resultado parcial |
| Usuario no autenticado | HTTP 401, `"No autenticado. Ve a /auth/login primero."` |

### Errores de Validación (Frontend)

| Situación | Comportamiento |
|-----------|---------------|
| Nombre de acción vacío | Toast de error, formulario no se envía |
| Prompt < 10 caracteres | Toast de error, formulario no se envía |
| Tipo de acción inválido | Toast de error, formulario no se envía |
| Prompt produce respuesta inesperada | Toast de error indicando ajustar el prompt, no se ejecuta ninguna acción |

## Estrategia de Testing

### Enfoque Dual

Se utilizan dos tipos de tests complementarios:

- **Tests unitarios**: Verifican ejemplos específicos, edge cases y condiciones de error concretas.
- **Tests de propiedades (PBT)**: Verifican propiedades universales con inputs generados aleatoriamente.

### Librería de Property-Based Testing

- **Backend (Python)**: `hypothesis` — ya configurada en el proyecto (directorio `.hypothesis/` existente).
- **Frontend (React)**: `fast-check` — PBT para JavaScript.

### Configuración de Tests de Propiedades

- Mínimo 100 iteraciones por test de propiedad.
- Cada test debe referenciar su propiedad del documento de diseño con un comentario.
- Formato del tag: **Feature: ai-quick-actions, Property {N}: {título}**
- Cada propiedad de corrección se implementa con UN SOLO test de propiedades.

### Tests Unitarios (Ejemplos y Edge Cases)

| Test | Tipo | Valida |
|------|------|--------|
| Motor IA no disponible retorna `AI_UNAVAILABLE` | Edge case | Req 1.5 |
| Cancelar vista previa no dispara llamadas API | Ejemplo | Req 1.6, 3.5 |
| Etiqueta existente se reutiliza (no se crea duplicada) | Edge case | Req 2.5 |
| Rate limit retorna código `RATE_LIMITED` con `retry_after` | Edge case | Req 6.1 |
| Endpoints de quick actions tienen rate limiting 15/min | Ejemplo | Req 6.3 |
| Acción con eliminación muestra ConfirmDialog | Ejemplo | Req 6.4 |
| Usuario no autenticado recibe HTTP 401 | Ejemplo | Req 6.5 |
| Formulario de nueva acción muestra campos requeridos | Ejemplo | Req 4.1 |
| Acciones personalizadas aparecen junto a predefinidas | Ejemplo | Req 4.4 |
| Barra se renderiza entre toolbar y lista de correos | Ejemplo | Req 5.1 |
| Botón "+" abre formulario de creación | Ejemplo | Req 5.4 |

### Tests de Propiedades

| Propiedad | Generadores | Iteraciones |
|-----------|-------------|-------------|
| P1: Planes con acciones válidas | Listas aleatorias de emails `{id, subject, from, snippet}`, action_type aleatorio | 100 |
| P2: Ejecución aplica acción correcta | Plans aleatorios con items de distintos action types, mocks de gmail_service | 100 |
| P3: Exclusión respetada | Plans aleatorios + subconjuntos aleatorios de IDs a excluir | 100 |
| P4: Contadores consistentes | Results aleatorios con listas de details `{success: bool}` | 100 |
| P5: Validación de acciones personalizadas | Strings aleatorios para name, prompt, actionType | 100 |
| P6: Round-trip localStorage | CustomActions aleatorias válidas | 100 |
| P7: Eliminación de acciones | Listas aleatorias de acciones + ID aleatorio de la lista | 100 |
| P8: Respuestas malformadas omitidas | Mezclas aleatorias de items válidos e inválidos en respuesta IA | 100 |
| P9: Estado de carga independiente | Conjuntos aleatorios de acciones con exactamente una en loading | 100 |
| P10: Resumen refleja contadores | Plans aleatorios con items de distintos action types | 100 |

### Dependencias de Testing

```
# Backend (ya existentes en el proyecto)
hypothesis>=6.100.0
pytest>=8.0.0

# Frontend (ya existentes o por añadir)
fast-check: ^3.15.0
@testing-library/react: ^14.0.0
vitest: ^1.0.0
```
