# Documento de Diseño — Workspace Hardening

## Resumen de Investigación

Se analizó el código fuente completo del proyecto para informar las decisiones de diseño:

- **`app/config.py`**: Carga variables de entorno con `os.getenv()` sin validación. No lanza errores si faltan variables críticas como `GOOGLE_CLIENT_ID`.
- **`app/gmail_service.py` y `app/drive_service.py`**: Ninguna función tiene `try/except`. Las excepciones de la API de Google se propagan sin contexto.
- **`app/hooks/hook_engine.py`**: Soporta `register()` y `trigger()` pero no tiene mecanismo de programación periódica. El hook `daily_cleanup` está definido en `app/hooks/daily_cleanup.py` pero solo se registra el hook `on_new_email` en `main.py`.
- **`app/ai_engine.py`**: Ya maneja fallback Gemini→Ollama y tiene `RateLimitError`, pero no hay rate limiting a nivel de endpoint HTTP.
- **`app/steering/loader.py`**: Lee `rules.yaml` y cachea, pero no expone `confirm_deletes` de `agent_limits` como función dedicada.
- **`requirements.txt`**: No incluye `slowapi` ni `APScheduler`. Se necesitan ambas dependencias.
- **Frontend**: Las acciones destructivas (`clean_spam`, `remove_duplicates`) se ejecutan directamente sin diálogo de confirmación.

## Panorama General

Este diseño aborda cinco mejoras transversales al AI Workspace Manager, todas orientadas a robustez y seguridad operativa. Los cambios se distribuyen entre backend (FastAPI) y frontend (React), sin alterar la arquitectura de agentes existente.

```mermaid
graph TD
    subgraph "Arranque"
        A[config.py] -->|validate_config| B{¿Variables OK?}
        B -->|No| C[ConfigurationError + exit]
        B -->|Sí| D[FastAPI inicia]
    end

    subgraph "Runtime"
        D --> E[Rate Limiter - slowapi]
        D --> F[Hook Scheduler - APScheduler]
        D --> G[Confirm Deletes Flow]
        D --> H[Error Wrappers - Gmail/Drive]
    end

    E --> I[Endpoints IA]
    F --> J[daily_cleanup cada 24h]
    G --> K[Preview → Confirm → Execute]
    H --> L[Excepciones contextuales]
```

## Arquitectura

La implementación se organiza en cinco módulos independientes que se integran en los puntos de entrada existentes:

1. **Validación de config** — Función `validate_config()` en `app/config.py`, invocada al importar el módulo (antes de que FastAPI arranque).
2. **Confirmación de deletes** — Flujo de dos pasos en los endpoints existentes (preview + confirm) controlado por `confirm_deletes` en steering rules. Componente `ConfirmDialog` en el frontend.
3. **Error wrappers** — Decorador o funciones wrapper en `gmail_service.py` y `drive_service.py` que capturan `HttpError` y relanza con contexto.
4. **Scheduler de hooks** — `APScheduler` integrado en el lifecycle de FastAPI para disparar `daily_cleanup` periódicamente.
5. **Rate limiting** — `slowapi` como middleware en los endpoints de IA, con límite de 15 req/min por IP.

No se crean nuevos módulos; los cambios se aplican en los archivos existentes salvo el componente `ConfirmDialog.jsx`.

## Componentes e Interfaces

### 1. Validación de Configuración (`app/config.py`)

```python
class ConfigurationError(Exception):
    """Error lanzado cuando faltan variables de entorno críticas."""
    pass

def validate_config() -> None:
    """Valida que las variables de entorno críticas estén presentes.
    
    Raises:
        ConfigurationError: con la lista de variables faltantes.
    """
```

Se invoca al final de `config.py` para que cualquier import del módulo dispare la validación. La excepción impide que FastAPI arranque.

### 2. Confirmación de Acciones Destructivas

**Backend — Flujo de dos pasos:**

Los endpoints destructivos aceptan un parámetro `confirmed: bool = False`. Cuando `confirm_deletes` es `true` en steering rules y `confirmed` es `false`, retornan una vista previa sin ejecutar.

```python
# Nuevo en steering/loader.py
def get_confirm_deletes() -> bool:
    """Retorna si se requiere confirmación para acciones destructivas."""

# Estructura de respuesta preview
{
    "status": "ok",
    "data": {
        "action": "delete",
        "requires_confirmation": True,
        "preview": {
            "count": 5,
            "items": [{"id": "...", "subject": "...", "reason": "spam"}]
        }
    }
}

# Estructura de respuesta ejecución confirmada
{
    "status": "ok",
    "data": {
        "action": "delete",
        "confirmed": True,
        "deleted": 5,
        "results": [...]
    }
}
```

**Frontend — `ConfirmDialog.jsx`:**

```jsx
// Props
{
  open: boolean,
  title: string,
  itemCount: number,
  items: Array<{id, name, reason}>,
  onConfirm: () => void,
  onCancel: () => void,
}
```

Se integra en `AgentsPanel.jsx`, `GmailPanel.jsx` y `DrivePanel.jsx` para las acciones `clean_spam`, `remove_duplicates` y eliminaciones individuales.

### 3. Error Wrappers para Servicios Google

```python
# Nuevo en gmail_service.py y drive_service.py
class GmailServiceError(Exception):
    """Error contextual de operaciones Gmail."""
    def __init__(self, operation: str, resource_id: str, original_error: Exception):
        ...

class DriveServiceError(Exception):
    """Error contextual de operaciones Drive."""
    def __init__(self, operation: str, resource_id: str, original_error: Exception):
        ...

def _handle_google_error(error: Exception, service_name: str, operation: str, resource_id: str) -> None:
    """Analiza el código HTTP del error y relanza con contexto apropiado.
    
    - 401 → mensaje de re-autenticación
    - 403 → mensaje de permisos/scope faltante
    - 429 → mensaje de cuota excedida
    - Otros → mensaje genérico con operación y recurso
    """
```

Cada función pública en ambos servicios se envuelve con `try/except` que llama a `_handle_google_error`.

### 4. Scheduler de Hooks (`app/main.py`)

```python
from apscheduler.schedulers.asyncio import AsyncIOScheduler

scheduler = AsyncIOScheduler()

@app.on_event("startup")
async def startup_scheduler():
    """Registra el hook daily_cleanup y programa su ejecución periódica."""
    hook_engine.register("daily_cleanup", "daily_cleanup", daily_cleanup)
    scheduler.add_job(
        lambda: hook_engine.trigger("daily_cleanup", {"credentials": get_credentials("default")}),
        "interval",
        hours=24,
        id="daily_cleanup_job",
    )
    scheduler.start()

@app.on_event("shutdown")
async def shutdown_scheduler():
    scheduler.shutdown(wait=False)
```

### 5. Rate Limiting (`app/main.py`)

```python
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={
            "status": "error",
            "detail": "Límite de peticiones excedido",
            "code": "RATE_LIMITED",
            "retry_after": exc.detail,  # segundos restantes
        },
    )
```

Cada endpoint de IA se decora con `@limiter.limit("15/minute")`.

## Modelos de Datos

### ConfigurationError

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `missing_vars` | `list[str]` | Nombres de las variables faltantes |
| `message` | `str` | Mensaje descriptivo con todas las variables |

### Preview de Confirmación (Pydantic)

```python
class DeletePreviewItem(BaseModel):
    id: str
    name: str          # subject para emails, filename para drive
    reason: str        # categoría o motivo de eliminación

class DeletePreview(BaseModel):
    action: str        # "delete"
    requires_confirmation: bool
    preview: dict      # {"count": int, "items": list[DeletePreviewItem]}

class DeleteResult(BaseModel):
    action: str
    confirmed: bool
    deleted: int
    results: list[dict]
```

### Errores Contextuales de Servicios Google

```python
class GoogleServiceError(Exception):
    operation: str       # ej: "list_emails", "delete_file"
    resource_id: str     # ej: msg_id, file_id
    status_code: int     # código HTTP del error original
    hint: str            # mensaje orientativo (re-auth, permisos, cuota)
```

`GmailServiceError` y `DriveServiceError` heredan de `GoogleServiceError`.

### Rate Limit Response

```python
{
    "status": "error",
    "detail": "Límite de peticiones excedido",
    "code": "RATE_LIMITED",
    "retry_after": 42  # segundos hasta próxima ventana
}
```


## Propiedades de Corrección

*Una propiedad es una característica o comportamiento que debe cumplirse en todas las ejecuciones válidas de un sistema — esencialmente, una declaración formal sobre lo que el sistema debe hacer. Las propiedades sirven como puente entre especificaciones legibles por humanos y garantías de corrección verificables por máquina.*

### Propiedad 1: Validación de variables críticas según provider

*Para cualquier* estado de configuración de variables de entorno y cualquier valor de `AI_PROVIDER`, `validate_config()` debe lanzar `ConfigurationError` si y solo si alguna variable crítica está ausente o vacía — donde las variables críticas son `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` siempre, más `GEMINI_API_KEY` cuando `AI_PROVIDER` es `"gemini"`. Cuando `AI_PROVIDER` es `"ollama"`, la ausencia de `GEMINI_API_KEY` no debe generar error.

**Valida: Requisitos 1.1, 1.2, 1.3, 1.5**

### Propiedad 2: Mensaje de error identifica todas las variables faltantes

*Para cualquier* subconjunto no vacío de variables críticas faltantes, el mensaje de la excepción `ConfigurationError` lanzada por `validate_config()` debe contener el nombre de cada variable faltante del subconjunto.

**Valida: Requisito 1.4**

### Propiedad 3: Flujo de confirmación de acciones destructivas

*Para cualquier* acción destructiva y cualquier combinación de `confirm_deletes` (bool) y `confirmed` (bool), el sistema debe ejecutar la eliminación si y solo si `confirm_deletes` es `false` O `confirmed` es `true`. En caso contrario, debe retornar una vista previa con `requires_confirmation: true` y la cuenta de elementos afectados, sin modificar datos.

**Valida: Requisitos 2.2, 2.3, 2.4**

### Propiedad 4: Lectura de confirm_deletes desde steering rules

*Para cualquier* archivo `rules.yaml` válido con un valor booleano en `agent_limits.confirm_deletes`, `get_confirm_deletes()` debe retornar exactamente ese valor booleano.

**Valida: Requisito 2.1**

### Propiedad 5: Diálogo de confirmación muestra la cantidad de elementos

*Para cualquier* dato de preview con una lista de elementos, el componente `ConfirmDialog` renderizado debe mostrar la cantidad de elementos a eliminar en su contenido.

**Valida: Requisito 2.5**

### Propiedad 6: Errores de servicios Google contienen contexto de operación y recurso

*Para cualquier* operación de Gmail o Drive y cualquier identificador de recurso, cuando la API de Google lanza una excepción, el error relanzado por el servicio debe contener el nombre de la operación y el identificador del recurso en su mensaje. Además, para errores HTTP 401 debe incluir indicación de re-autenticación, para 403 debe mencionar permisos/scope, y para 429 debe indicar cuota excedida.

**Valida: Requisitos 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8**

### Propiedad 7: Hook de limpieza diaria ejecuta ambas tareas

*Para cualquier* disparo del evento `daily_cleanup` con credenciales válidas, el `Hook_Limpieza_Diaria` debe invocar tanto la limpieza de newsletters como la detección de duplicados, retornando resultados de ambas operaciones.

**Valida: Requisito 4.3**

### Propiedad 8: Resiliencia del motor de hooks ante fallos

*Para cualquier* hook registrado que lance una excepción durante su ejecución, el `HookEngine` debe registrar el error en su log interno (con status `"error"`) y continuar operando sin propagar la excepción al caller.

**Valida: Requisito 4.4**

### Propiedad 9: Rate limiting rechaza peticiones excedentes independientemente del provider

*Para cualquier* usuario (identificado por IP) y cualquier estado del provider de IA (Gemini u Ollama), al enviar más de 15 peticiones en un minuto a cualquier endpoint de IA, la petición número 16 debe ser rechazada con código HTTP 429.

**Valida: Requisitos 5.2, 5.5**

### Propiedad 10: Respuesta de rate limit incluye retry_after

*Para cualquier* petición rechazada por rate limiting, la respuesta debe tener código HTTP 429 y un cuerpo JSON con el campo `retry_after` conteniendo un número positivo de segundos.

**Valida: Requisito 5.3**

## Manejo de Errores

### Errores de Configuración (Arranque)

| Situación | Comportamiento |
|-----------|---------------|
| Variable crítica faltante | `ConfigurationError` con lista de variables. La app no arranca. |
| `rules.yaml` malformado | `yaml.YAMLError` propagado. La app no arranca. |

### Errores de Servicios Google (Runtime)

| Código HTTP | Tipo de Error | Mensaje Orientativo |
|-------------|--------------|---------------------|
| 401 | Credenciales inválidas | "Necesitas re-autenticarte en /auth/login" |
| 403 | Permisos insuficientes | "Falta el permiso: {scope}" |
| 429 | Cuota excedida | "Se ha excedido la cuota de la API de Google. Intenta más tarde." |
| Otros | Error genérico | "Error en {operación} para recurso {id}: {detalle}" |

Todos los errores se registran con `logger.error()` incluyendo operación y recurso antes de relanzar.

### Errores de Rate Limiting

Respuesta estándar HTTP 429 con `retry_after`. El frontend puede usar este valor para mostrar un countdown al usuario.

### Errores de Hooks

Los errores en hooks se capturan dentro de `HookEngine.trigger()` (ya implementado), se registran en el log interno, y no interrumpen el sistema. El scheduler de APScheduler también captura excepciones para evitar que un fallo detenga la programación.

### Errores de Confirmación

Si el usuario envía `confirmed=true` pero los elementos ya no existen (eliminados por otro proceso), cada operación individual falla silenciosamente y se reporta en el resultado con `success: false`.

## Estrategia de Testing

### Enfoque Dual

Se utilizan dos tipos de tests complementarios:

- **Tests unitarios**: Verifican ejemplos específicos, edge cases y condiciones de error concretas.
- **Tests de propiedades (PBT)**: Verifican propiedades universales con inputs generados aleatoriamente.

### Librería de Property-Based Testing

- **Backend (Python)**: `hypothesis` — la librería estándar de PBT para Python.
- **Frontend (React)**: `fast-check` — PBT para JavaScript/TypeScript.

### Configuración de Tests de Propiedades

- Mínimo 100 iteraciones por test de propiedad.
- Cada test debe referenciar su propiedad del documento de diseño con un comentario:
  `# Feature: workspace-hardening, Property {N}: {título}`

### Tests Unitarios (Ejemplos y Edge Cases)

| Test | Tipo | Valida |
|------|------|--------|
| Startup con todas las variables presentes no lanza error | Ejemplo | Req 1.1-1.3 |
| `get_confirm_deletes()` retorna `true` por defecto | Ejemplo | Req 2.1 |
| Cancelar diálogo no dispara API call | Ejemplo | Req 2.6 |
| Endpoints específicos tienen rate limiting | Ejemplo | Req 5.4 |
| Hook `daily_cleanup` registrado al arranque | Ejemplo | Req 4.1 |
| Scheduler configurado con intervalo de 24h | Ejemplo | Req 4.2 |
| Trigger manual de `daily_cleanup` funciona | Ejemplo | Req 4.5 |
| Error 401 en Gmail incluye mensaje de re-auth | Edge case | Req 3.3 |
| Error 403 en Drive incluye scope faltante | Edge case | Req 3.6 |
| Error 429 en Gmail incluye mensaje de cuota | Edge case | Req 3.7 |
| Flujo de confirmación aplicado a `clean_spam`, `remove_duplicates` y deletes individuales | Ejemplo | Req 2.7 |

### Tests de Propiedades

| Propiedad | Generadores | Iteraciones |
|-----------|-------------|-------------|
| P1: Validación de config | Configs aleatorias (presencia/ausencia de cada var, AI_PROVIDER aleatorio) | 100 |
| P2: Mensaje de error | Subconjuntos aleatorios de variables faltantes | 100 |
| P3: Flujo de confirmación | Combinaciones de `confirm_deletes` × `confirmed` × lista aleatoria de items | 100 |
| P4: Lectura confirm_deletes | YAML aleatorio con `confirm_deletes` true/false | 100 |
| P5: Diálogo muestra cantidad | Listas aleatorias de preview items | 100 |
| P6: Errores con contexto | Operaciones aleatorias × resource IDs aleatorios × códigos HTTP (401,403,429,500) | 100 |
| P7: Hook ejecuta ambas tareas | Credenciales mock aleatorias | 100 |
| P8: Resiliencia de hooks | Hooks que lanzan excepciones aleatorias | 100 |
| P9: Rate limiting | Secuencias de N peticiones (N > 15) con provider aleatorio | 100 |
| P10: Respuesta rate limit | Peticiones rechazadas con distintos endpoints | 100 |

### Dependencias de Testing

```
# requirements-dev.txt (nuevas)
hypothesis>=6.100.0
pytest>=8.0.0
pytest-asyncio>=0.23.0
httpx>=0.27.0  # ya existe, para TestClient de FastAPI

# frontend package.json (nuevas)
fast-check: ^3.15.0
@testing-library/react: ^14.0.0
@testing-library/jest-dom: ^6.0.0
vitest: ^1.0.0
```
