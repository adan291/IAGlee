# Documento de Diseño

## Overview

Esta funcionalidad añade **categorización automática de correos mediante IA** al AI Workspace Manager, con foco prioritario en cuentas de **Hotmail/Outlook (Microsoft)**. El principio rector es la **fricción cero**: el usuario inicia sesión en Hotmail/Outlook y/o Gmail como lo hace habitualmente, concede los permisos OAuth requeridos y, desde ese momento, sus correos se organizan solos. No hay reglas que definir, ni etiquetas que crear, ni pasos de configuración.

### Visión de producto

1. **Inicio de sesión natural**: el usuario se autentica contra Microsoft y/o Google y concede los scopes OAuth necesarios. Esta spec **consume** la infraestructura de conexión y resolución de credenciales de la spec `multi-account-providers` (`Credential_Resolver`, `ConnectionManager`, `AccountRegistry`); no la redefine.
2. **Correos separados por proveedor**: el usuario ve sus correos diferenciados por cuenta/proveedor conectado (Hotmail, Gmail, etc.). Cada resultado de categorización lleva un campo `provider` que indica su origen.
3. **Organización y categorización desde la herramienta**: dentro de la aplicación, el usuario ve la Categoria asignada a cada correo, puede filtrar por Categoria y corregir la Categoria de un correo con un único clic.
4. **Categorización automática y sin configuración**: el `Sistema_Categorizacion` detecta los correos sin Categoria y los clasifica en segundo plano usando el `Motor_IA`, asignando una Categoria de una `Taxonomia_Predeterminada` fija.
5. **Categorías nativas de Microsoft (prioridad Outlook)**: cuando el proveedor es Outlook, la Categoria se aplica como **categoría nativa de Microsoft** (Outlook categories) mediante Microsoft Graph, de forma **no destructiva e idempotente**, conservando las categorías previas y sin duplicar. Así el usuario ve la misma organización en el cliente nativo de Outlook.

### Alcance

**Incluye**: módulo de orquestación de categorización (backend), taxonomía predeterminada y su normalización, ruta de aplicación de categorías nativas de Outlook, capa de persistencia de clasificaciones, fallback de IA + batching + límite de uso, integración multi-proveedor con scoping por proveedor, panel frontend de categorías, y un endpoint de categorización con respuestas consistentes.

**No incluye** (cubierto por otras specs): conexión de cuentas y ciclo de vida de tokens (`multi-account-providers`); acciones manuales por clic tipo Limpiar/Auto-etiquetar/Organizar con vista previa (`ai-quick-actions`).

### Reutilización de la arquitectura existente

| Pieza existente | Ubicación | Uso en esta spec |
|---|---|---|
| `EmailProvider` (interfaz) | `app/providers/base.py` | Contrato único para listar correos y aplicar categorías. El `Sistema_Categorizacion` solo invoca la interfaz. |
| `OutlookProvider` | `app/providers/microsoft/outlook.py` | `apply_label` ya es no destructivo e idempotente (lee `categories`, añade si falta, hace PATCH). Ruta nativa de Microsoft. |
| `GmailProvider` | `app/providers/google/gmail.py` | Aplicación de Categoria como etiqueta de Gmail. |
| `AccountRegistry` / `registry` | `app/providers/__init__.py` | Obtener el `EmailProvider` por `provider_id` y saber qué proveedores están conectados. |
| `CredentialResolver` | `app/providers/credential_resolver.py` | Resolver credenciales OAuth por `provider_id` (`resolve`, `refresh_if_expired`). |
| `ai_engine` | `app/ai_engine.py` | `classify_email` / `analyze_emails_batch`, fallback Gemini→Ollama, `RateLimitError`. |
| Tabla `classifications` | `app/cache.py` (`save_classifications`, `get_classifications`) | Persistencia multi-proveedor vía `provider_id`. |
| `limiter` | `app/deps.py` (slowapi) | Rate limiting del endpoint de IA (15/min). |

## Architecture

El `Sistema_Categorizacion` es un servicio de orquestación sin estado que coordina cuatro colaboradores: resolución de credenciales, proveedor de correo (interfaz abstracta), motor de IA con control de tasa, y almacén de clasificaciones. Nunca referencia clases concretas de proveedor: las obtiene del `registry` por `provider_id`.

```mermaid
flowchart TD
    UI["Panel_Categorias (React)"] -->|"POST /categorization/run?provider=outlook"| EP["Router categorization (FastAPI)"]
    UI -->|"POST /categorization/correct"| EP

    EP --> SVC["CategorizationService (Sistema_Categorizacion)"]

    SVC -->|"resolve(provider_id)"| CR["CredentialResolver"]
    CR --> TS[("tokens_v2 / cache.db")]

    SVC -->|"get_email(provider_id)"| REG["AccountRegistry"]
    REG --> EPROV["EmailProvider (interfaz)"]
    EPROV -.-> OUT["OutlookProvider\n(categorías nativas MS Graph)"]
    EPROV -.-> GML["GmailProvider"]

    SVC -->|"clasificar lote"| RL["RateLimiter + Batcher (15 req/min, lotes de 100)"]
    RL --> AI["ai_engine: classify_email / analyze_emails_batch"]
    AI -->|"primario"| GEM["Gemini"]
    AI -->|"fallback"| OLL["Ollama (local)"]

    SVC -->|"normalizar"| TAX["Taxonomia_Predeterminada\n(normalize_category)"]

    SVC -->|"save/get classifications (provider_id)"| CLS[("classifications / cache.db")]

    SVC -->|"status / data"| EP
    EP --> UI
```

### Flujo de categorización automática (camino feliz)

```mermaid
sequenceDiagram
    participant UI as Panel_Categorias
    participant API as Router categorization
    participant SVC as CategorizationService
    participant CR as CredentialResolver
    participant P as EmailProvider (Outlook)
    participant AI as ai_engine (+RateLimiter)
    participant DB as classifications

    UI->>API: POST /categorization/run?provider=outlook
    API->>SVC: categorize_inbox("outlook", max=100)
    SVC->>CR: resolve("outlook")
    CR-->>SVC: ResolvedCredentials
    SVC->>P: list_emails(creds, max_results=100)
    P-->>SVC: emails[]
    SVC->>DB: get_classifications(ids, "outlook")
    DB-->>SVC: ya_categorizados (reutilizar)
    loop por cada correo SIN Categoria (lotes, respetando 15 req/min)
        SVC->>AI: classify_email(sender, subject, body[:10000])
        AI-->>SVC: {category: "..."}
        SVC->>SVC: normalize_category() -> Categoria taxonomía
        SVC->>P: apply_label(creds, id, Categoria)  %% categoría nativa MS
        SVC->>DB: save_classifications({id: {category}}, "outlook")
    end
    SVC-->>API: {categorizados[], omitidos[]}
    API-->>UI: {status:"ok", data:{...}, message:"..."}
```

### Decisiones de arquitectura y su justificación

- **Servicio de orquestación dedicado (`CategorizationService`)** en `app/services/categorization.py`, en línea con `MultiProviderEmailService`. Mantiene el router delgado y la lógica testeable de forma aislada (clave para el property-based testing).
- **Taxonomía como módulo puro** (`app/categorization/taxonomy.py`): la normalización de nombres de Categoria es una función pura sin E/S, ideal para PBT y reutilizable por backend y validaciones.
- **Aplicación de Categoria solo vía interfaz `EmailProvider`** (Req 7.4): el servicio nunca importa `OutlookProvider`/`GmailProvider` directamente; los obtiene del `registry`. La idempotencia y no destructividad para Outlook ya viven en `OutlookProvider.apply_label`.
- **Reutilización del slice de cuerpo a 10.000 caracteres** (Req 1.2): el `classify_email` actual recorta a 2.000 caracteres. Para categorización se usará un prompt específico (`CATEGORIZE_EMAIL_PROMPT`) que recorta a 10.000, sin modificar el comportamiento del `classify_email` legado usado por otras specs.
- **Control de tasa explícito** (Req 6.3): un componente `AICategorizer` encola las peticiones para respetar el límite de 15 req/min del `Motor_IA`, además del `limiter` de slowapi a nivel de endpoint.
- **Fail-soft por correo, fail-safe global**: un fallo de IA o de formato en un correo asigna "Otro" y continúa (Req 1.7, 1.8, 2.5, 6.4); un fallo de credenciales o de indisponibilidad total del proveedor aborta sin modificar correos y devuelve un código de error (Req 7.7, 7.8, 6.2).

## Components and Interfaces

### 1. Taxonomía predeterminada — `app/categorization/taxonomy.py`

Módulo puro que define la `Taxonomia_Predeterminada` y la normalización de nombres.

```python
DEFAULT_TAXONOMY: tuple[str, ...] = (
    "Facturas", "Trabajo", "Personal", "Newsletters",
    "Promociones", "Importante", "Otro",
)
FALLBACK_CATEGORY = "Otro"
MAX_CATEGORY_LENGTH = 255

def is_valid_category(name: str) -> bool:
    """True si `name` pertenece exactamente a la Taxonomia_Predeterminada."""

def normalize_category(raw: str | None) -> str:
    """Mapea una Categoria cruda de la IA a una Categoria de la taxonomía.

    Compara sin distinción de mayúsculas/minúsculas y omitiendo espacios
    iniciales/finales (str.strip + casefold). Si no coincide con ninguna
    categoría de la taxonomía, retorna "Otro" (FALLBACK_CATEGORY).
    """

def is_applicable_name(name: str) -> bool:
    """Valida el nombre antes de aplicarlo al proveedor:
    no vacío tras strip y longitud <= 255 (Req 3.6)."""
```

- **Req 2.1**: la taxonomía contiene exactamente las siete categorías y no admite otras.
- **Req 2.2 / 2.3**: `normalize_category` implementa la comparación case-insensitive con `strip`, devolviendo "Otro" para no coincidencias.
- **Req 3.6**: `is_applicable_name` rechaza nombre vacío o > 255 caracteres.

### 2. Categorizador con IA — `app/categorization/ai_categorizer.py`

Envuelve al `ai_engine` añadiendo el prompt de categorización (slice de 10.000 caracteres), el control de tasa de 15 req/min, el reintento de errores transitorios y el fallback a "Otro".

```python
CATEGORIZE_EMAIL_PROMPT = """Clasifica este correo en EXACTAMENTE una de estas categorías:
Facturas, Trabajo, Personal, Newsletters, Promociones, Importante, Otro.
Devuelve SOLO JSON: {{"category": "<una de las anteriores>"}}.

De: {sender}
Asunto: {subject}
Contenido: {body}
"""

class AICategorizer:
    def __init__(self, rate_limit_per_min: int = 15, request_timeout_s: int = 30): ...

    def categorize_one(self, sender: str, subject: str, body: str) -> CategoryOutcome:
        """Clasifica un correo. Recorta el cuerpo a 10.000 caracteres.
        - Éxito: retorna CategoryOutcome(category=normalize_category(resp["category"]))
        - JSON inválido / sin category / timeout / error: CategoryOutcome("Otro", fallback=True, reason=...)
        Reintenta errores transitorios de Gemini hasta 3 veces antes de conmutar a Ollama (Req 6.6).
        Propaga RateLimitError para que el orquestador aplique encolado/RATE_LIMITED.
        """

    def categorize_batch(self, emails: list[EmailLite]) -> list[CategoryOutcome]:
        """Procesa una lista respetando 15 req/min (encola lo que exceda hasta
        el siguiente intervalo de 60s). Un fallo por correo no detiene el lote."""
```

- **Req 1.2**: usa remitente + asunto + primeros 10.000 caracteres del cuerpo; timeout de 30s por correo.
- **Req 1.7 / 2.5 / 6.4**: timeout, error o JSON inválido ⇒ Categoria "Otro" y continuar; se registra en log sin exponer credenciales.
- **Req 6.1 / 6.6**: error transitorio de Gemini ⇒ hasta 3 reintentos; rate limit/timeout/agotamiento ⇒ fallback a Ollama (ya implementado en `ai_engine._ask_ai`).
- **Req 6.3**: encolado para respetar 15 req/min.
- **Req 6.2**: si Gemini y Ollama son inaccesibles, propaga `AIUnavailableError` para que el orquestador devuelva `AI_UNAVAILABLE` sin alterar las Categorias previas.
- **Req 6.5**: `RateLimitError` se traduce a código `RATE_LIMITED` con `retry_after` en segundos.

### 3. Orquestador — `app/services/categorization.py` (`Sistema_Categorizacion`)

```python
class CategorizationService:
    def __init__(self,
                 resolver: CredentialResolver | None = None,
                 categorizer: AICategorizer | None = None,
                 registry_ref=registry): ...

    def resolve_target_provider(self, provider: str | None) -> str:
        """Selecciona el proveedor objetivo (Req 7.6):
        - Si `provider` está presente y conectado -> ese proveedor.
        - Si `provider` está presente y NO conectado -> ProviderNotConnectedError.
        - Si `provider` es None -> 'outlook' si está conectado; si no, el primer
          proveedor de email conectado disponible.
        """

    def categorize_inbox(self, provider: str | None, max_emails: int = 100) -> CategorizationResult:
        """Camino principal de categorización automática.
        1. resolve_target_provider + CredentialResolver.resolve (Req 7.1, 7.2, 7.3, 7.7).
        2. list_emails(max_results<=100) vía interfaz EmailProvider (Req 1.1, 7.4, 7.8).
        3. get_classifications(ids, provider_id): reutiliza las ya categorizadas (Req 4.3).
        4. Para cada correo sin Categoria: AICategorizer -> normalize -> apply_category -> persist.
        5. Devuelve categorizados[] y omitidos[] con motivo (Req 9.1, 9.3).
        """

    def apply_category(self, provider_id, creds, email_id, category) -> ApplyOutcome:
        """Aplica la Categoria SOLO vía EmailProvider.apply_label (Req 4.1).
        Valida el nombre (Req 3.6). Reintenta hasta 3 veces la
        recuperación/conservación de categorías existentes (Req 3.5).
        Idempotente y no destructiva (Req 3.2, 4.2)."""

    def persist_category(self, provider_id, email_id, category) -> bool:
        """save_classifications con hasta 3 reintentos (Req 1.9). Si todos
        fallan, deja el correo como no categorizado y reporta error sin
        detener el resto."""

    def recategorize_email(self, provider, email_id, category) -> CategorizationResult:
        """Corrección manual de un clic (Req 8.3, 8.7, 8.8):
        valida la Categoria contra la taxonomía, la aplica vía EmailProvider y
        luego actualiza el Almacen_Clasificaciones. Si la persistencia falla
        tras aplicar en el proveedor, conserva la Categoria aplicada y reporta
        que no se guardó de forma persistente (Req 8.4)."""

    def reject_destructive(self, requested_ops: list[str]) -> None:
        """Si la solicitud incluye delete/trash/empty-trash/move-to-trash,
        lanza OperationNotAllowedError -> código OPERATION_NOT_ALLOWED (Req 4.4)."""
```

**Operaciones permitidas**: el servicio solo invoca `EmailProvider.apply_label` y los métodos de lectura (`list_emails`, `get_email`). Nunca llama a `delete_email`, `archive_email` ni mueve correos (Req 4.1).

### 4. Ruta de categorías nativas de Outlook

No requiere código nuevo en el proveedor: `OutlookProvider.apply_label` (ya existente) cumple los requisitos:

- Lee `categories` actuales del mensaje vía Graph, añade la nueva solo si no está presente y hace `PATCH` ⇒ **no destructivo + idempotente** (Req 3.2, 4.2).
- `get_or_create_label` retorna el nombre sin crear nada: las categorías de Microsoft se crean implícitamente al asignarlas (Req 3.3).
- `get_email`/`list_emails` exponen `categories` como `labels`, de modo que una Categoria aplicada aparece en las etiquetas devueltas (Req 3.4).

El orquestador añade alrededor de esa llamada: validación de nombre (Req 3.6) y reintento hasta 3 veces con cancelación segura si no se logra conservar las categorías existentes (Req 3.5), aplicando la operación dentro del límite de 5 s por correo (Req 3.1).

### 5. Capa de persistencia — `classifications` en `cache.db`

Reutiliza `save_classifications(classifications, provider_id)` y `get_classifications(email_ids, provider_id)`. La forma del valor persistido para esta spec es `{"category": "<Categoria>"}`.

**Decisión de esquema (clave por combinación)**: la tabla actual usa `email_id` como PRIMARY KEY con una columna `provider_id`. El Req 5.4 exige *como máximo un registro por combinación (email_id, provider_id)*. Para soportar correctamente identificadores de correo que pudieran colisionar entre proveedores, el diseño introduce una migración que convierte la unicidad a la clave compuesta `(email_id, provider_id)`:

```sql
-- migrate_classifications_pk() en app/cache.py (idempotente)
CREATE TABLE IF NOT EXISTS classifications_v2 (
    email_id    TEXT NOT NULL,
    provider_id TEXT NOT NULL DEFAULT 'google',
    classification_json TEXT NOT NULL,
    classified_at REAL NOT NULL,
    PRIMARY KEY (email_id, provider_id)
);
-- Copia de datos existentes y reemplazo; índice por provider_id para Req 5.3.
CREATE INDEX IF NOT EXISTS idx_classifications_v2_provider
    ON classifications_v2(provider_id);
```

`save_classifications` usa `INSERT OR REPLACE` sobre la clave compuesta, garantizando a lo sumo un registro por combinación tanto al crear como al reemplazar (Req 5.4) y conservando el registro previo si el guardado falla (Req 5.7, vía transacción que no se compromete ante error). `get_classifications(ids, provider_id)` filtra por `provider_id` y devuelve solo esas clasificaciones, o un conjunto vacío si no hay ninguna (Req 5.3, 5.6). La consulta no crea registros al leer (Req 5.6) y los datos persisten entre sesiones (Req 5.5).

### 6. Endpoint de categorización — `app/routers/categorization.py`

Router nuevo registrado en `app/main.py` (`app.include_router(categorization.router)`), siguiendo el patrón de los routers existentes y las convenciones de respuesta del proyecto.

```python
router = APIRouter(prefix="/categorization", tags=["categorization"])

@router.post("/run")
@limiter.limit("15/minute")
def run_categorization(request: Request, body: CategorizeRequest):
    """Dispara la categorización automática del inbox del proveedor objetivo."""
    # 1. reject_destructive(body.operations) -> OPERATION_NOT_ALLOWED (Req 4.4)
    # 2. resolve_target_provider(body.provider):
    #      presente y no conectado -> 401 PROVIDER_NOT_CONNECTED (Req 7.3, 9.6)
    #      ausente -> default Outlook / primer conectado (Req 7.6)
    #      estado no verificable -> seguir con todos los conectados (Req 9.5)
    # 3. categorize_inbox(...) -> respuesta consistente (Req 9.1, 9.3)

@router.post("/correct")
@limiter.limit("15/minute")
def correct_categorization(request: Request, body: CorrectRequest):
    """Corrección manual de la Categoria de un correo (un clic)."""
    # recategorize_email(provider, email_id, category) (Req 8.3, 8.4, 8.7, 8.8)

@router.get("/classifications")
def get_inbox_classifications(provider: str | None = Query(None)):
    """Devuelve las Categorias persistidas para pintar las insignias (Req 8.1, 8.5)."""
```

Convenciones de respuesta (Req 9.1, 9.2):

```json
// Éxito
{"status": "ok", "data": {"provider": "outlook", "categorized": [...], "skipped": [...]}, "message": "..."}
// Error
{"status": "error", "detail": "...", "code": "ERROR_CODE"}
```

### 7. Frontend — `Panel_Categorias` (React 18 + Vite)

Componente nuevo en `frontend/src/components/CategoriasPanel.jsx`, integrado en el dashboard y alimentado por `frontend/src/api.js`.

| Elemento UI | Comportamiento | Requisito |
|---|---|---|
| Insignia de Categoria | Una única insignia por correo con el nombre de la Categoria | 8.1 |
| Estado "Sin categorizar" | Se muestra mientras el correo no tiene Categoria asignada | 8.6 |
| Control de filtro | Filtra por Categoria de la taxonomía; refleja resultados ≤ 2 s | 8.2 |
| Estado vacío de filtro | Mensaje "no hay correos en esta categoría" cuando el filtro no encuentra coincidencias | 8.9 |
| Corrección de un clic | Selector de Categoria que dispara `POST /categorization/correct` (≤ 5 s) | 8.3 |
| Indicador de progreso | Muestra procesados/pendientes durante la categorización, sin bloquear el inbox | 1.4 |
| Indicación de éxito | Tras corregir, actualiza la insignia y muestra feedback de éxito | 8.8 |
| Indicación de error | Si la persistencia falla tras aplicar, avisa que el cambio no se guardó | 8.4 |
| Cero configuración | Al abrir por primera vez muestra las Categorias automáticas sin pasos extra | 8.5 |
| Separación por proveedor | Insignia/columna de proveedor por correo (consume campo `provider`) | Visión de producto |

El indicador de progreso es best-effort: si no logra mostrarse, la categorización continúa hasta completarse (Req 1.6).

## Data Models

### Resultado de categoría (interno)

```python
@dataclass
class CategoryOutcome:
    category: str            # Siempre una Categoria de la Taxonomia_Predeterminada
    fallback: bool = False   # True si se asignó "Otro" por error/timeout/invalidez
    reason: str | None = None  # Motivo legible cuando fallback=True (para log/omitidos)
```

### Registro de clasificación persistido

```python
# Valor en classifications_v2.classification_json
{"category": "Facturas"}
# Clave: (email_id, provider_id)
```

### Modelos de petición/respuesta del endpoint (Pydantic en `app/schemas.py`)

```python
class CategorizeRequest(BaseModel):
    provider: str | None = None          # Req 7.2, 7.6
    max_emails: int = 100                 # tope de lote (Req 1.1), <=100
    operations: list[str] = []            # debe estar vacío; cualquier op destructiva -> OPERATION_NOT_ALLOWED (Req 4.4)

class CorrectRequest(BaseModel):
    provider: str | None = None
    email_id: str
    category: str                         # debe pertenecer a la taxonomía

@dataclass
class CategorizedEmail:
    id: str
    category: str
    provider: str                         # Req 7.5
    fallback: bool = False

@dataclass
class SkippedEmail:
    id: str
    reason: str                           # motivo de omisión legible (Req 9.3)
    provider: str

@dataclass
class CategorizationResult:
    provider: str
    categorized: list[CategorizedEmail]
    skipped: list[SkippedEmail]
    pending: int = 0                      # para el indicador de progreso (Req 1.4)
```

### Taxonomía (constante)

```
Facturas | Trabajo | Personal | Newsletters | Promociones | Importante | Otro
```

### Códigos de error (contrato del endpoint)

| Código | HTTP | Cuándo | Requisito |
|---|---|---|---|
| `PROVIDER_NOT_CONNECTED` | 401 | Proveedor especificado no conectado | 7.3, 9.6 |
| `OPERATION_NOT_ALLOWED` | 400 | Solicitud incluye eliminación/papelera/movimiento | 4.4 |
| `AI_UNAVAILABLE` | 503 | Gemini y Ollama inaccesibles | 6.2 |
| `RATE_LIMITED` | 429 | Límite de peticiones del Motor_IA; incluye `retry_after` (s) | 6.5 |
| `PROVIDER_CREDENTIALS_ERROR` | 401 | `Credential_Resolver` no obtiene credenciales válidas | 7.7 |
| `PROVIDER_UNAVAILABLE` | 502 | Proveedor conectado pero su servicio de correo no responde | 7.8 |
| `CATEGORY_APPLY_FAILED` | 502 | No se pudo aplicar/conservar categorías tras 3 intentos | 3.5, 4.5 |
| `INVALID_CATEGORY` | 400 | Nombre de Categoria vacío o > 255 caracteres | 3.6 |
| `PERSISTENCE_ERROR` | 500 | Falla la persistencia tras 3 reintentos | 1.9, 5.7 |
| `INVALID_PROVIDER` | 400 | Parámetro de proveedor presente pero inválido (corrección) | 9.6 |

## Correctness Properties

*Una propiedad es una característica o comportamiento que debe cumplirse en todas las ejecuciones válidas de un sistema; en esencia, una afirmación formal sobre lo que el sistema debe hacer. Las propiedades sirven de puente entre las especificaciones legibles por humanos y las garantías de corrección verificables por máquina.*

Las siguientes propiedades se derivan del análisis previo (prework). Cada una está universalmente cuantificada y referencia las cláusulas de requisitos que valida. Los criterios de UI (renderizado de insignias, feedback), los mapeos de error concretos y el cableado de integración se cubren con tests de ejemplo/integración en la Estrategia de Pruebas, no como propiedades.

### Property 1: Selección de proveedor objetivo por defecto

*Para cualquier* estado de conexión de proveedores, `resolve_target_provider(None)` retorna "outlook" si Outlook está conectado; en caso contrario retorna el primer proveedor de email conectado disponible; y si ninguno está conectado, señala un error de proveedor no conectado.

**Validates: Requirements 7.6**

### Property 2: Scoping y atribución por proveedor

*Para cualquier* `provider_id` especificado y conectado, todos los correos categorizados y omitidos pertenecen a ese proveedor y cada resultado incluye un campo `provider` igual a ese `provider_id`.

**Validates: Requirements 7.2, 7.5**

### Property 3: Normalización a la taxonomía

*Para cualquier* cadena cruda devuelta por la IA, `normalize_category` retorna siempre un miembro de la `Taxonomia_Predeterminada`; si la cadena, tras omitir espacios iniciales/finales y comparar sin distinción de mayúsculas/minúsculas, coincide con una categoría de la taxonomía, retorna esa categoría canónica; en cualquier otro caso retorna "Otro".

**Validates: Requirements 1.3, 1.8, 2.2, 2.3**

### Property 4: Totalidad y pertenencia de la categorización

*Para cualquier* lista de correos enviada a categorizar, cada correo recibe exactamente una Categoria y toda Categoria asignada pertenece a la `Taxonomia_Predeterminada` (las siete categorías fijas).

**Validates: Requirements 2.1, 2.4**

### Property 5: Respaldo a "Otro" ante fallo de IA

*Para cualquier* correo cuya llamada al Motor_IA expire, retorne error, retorne una respuesta sin Categoria o retorne JSON inválido, el resultado asignado es "Otro" (marcado como fallback) y el procesamiento del resto de correos del lote continúa.

**Validates: Requirements 1.7, 2.5, 6.4**

### Property 6: Validación del nombre de Categoria

*Para cualquier* nombre candidato de Categoria que sea vacío tras omitir espacios o que exceda 255 caracteres, la aplicación de esa Categoria se rechaza y el correo permanece sin cambios.

**Validates: Requirements 3.6**

### Property 7: Aplicación idempotente y no destructiva

*Para cualquier* conjunto de categorías ya presentes en un correo y cualquier Categoria válida nueva, tras aplicar la Categoria el correo conserva todas sus categorías previas más la nueva, con exactamente una instancia de cada una (sin duplicados) y sin eliminar ninguna; aplicar la misma Categoria dos veces produce el mismo resultado que aplicarla una vez.

**Validates: Requirements 3.2, 3.4, 4.2**

### Property 8: Solo operaciones de etiquetado

*Para cualquier* ejecución de categorización sobre un conjunto de correos, el `Sistema_Categorizacion` no invoca ninguna operación destructiva del proveedor (eliminar, archivar, mover a papelera ni modificar contenido); únicamente invoca la aplicación de Categorias y métodos de lectura.

**Validates: Requirements 4.1**

### Property 9: Rechazo de operaciones destructivas

*Para cualquier* solicitud de categorización que incluya al menos una operación de eliminación, vaciado o movimiento a papelera, el sistema rechaza la solicitud con el código `OPERATION_NOT_ALLOWED` y ningún correo es modificado.

**Validates: Requirements 4.4**

### Property 10: Reutilización de clasificaciones existentes

*Para cualquier* inbox en el que algunos correos ya tienen una Categoria registrada en el `Almacen_Clasificaciones`, esos correos no se envían al Motor_IA y reutilizan la Categoria registrada.

**Validates: Requirements 4.3**

### Property 11: Round-trip de persistencia

*Para cualquier* identificador de correo, `provider_id` y Categoria, guardar la clasificación y luego recuperarla para el mismo correo y `provider_id` retorna una Categoria de valor idéntico al almacenado, incluso si la recuperación ocurre fuera de la sesión de guardado.

**Validates: Requirements 5.1, 5.2, 5.5**

### Property 12: Aislamiento por proveedor en la persistencia

*Para cualquier* conjunto de clasificaciones almacenadas para varios proveedores, consultar por un `provider_id` retorna únicamente las clasificaciones asociadas a ese `provider_id`, y un conjunto vacío cuando no existe ninguna para ese `provider_id`.

**Validates: Requirements 5.3**

### Property 13: Unicidad por combinación

*Para cualquier* secuencia de guardados para la misma combinación (identificador de correo, `provider_id`), el `Almacen_Clasificaciones` mantiene como máximo un registro para esa combinación, que conserva el último valor guardado.

**Validates: Requirements 5.4**

### Property 14: La lectura no crea registros

*Para cualquier* combinación (identificador de correo, `provider_id`) sin Categoria almacenada, la consulta retorna un resultado vacío y el número de registros del `Almacen_Clasificaciones` no cambia.

**Validates: Requirements 5.6**

### Property 15: Respeto del límite de tasa del Motor_IA

*Para cualquier* secuencia de solicitudes de categorización, el número de llamadas efectivas al Motor_IA dentro de cualquier ventana de 60 segundos no supera 15; las solicitudes que exceden el límite se encolan hasta el siguiente intervalo.

**Validates: Requirements 6.3**

### Property 16: Partición de categorizados y omitidos

*Para cualquier* ejecución de categorización, cada correo de entrada aparece exactamente una vez: o bien en la lista de categorizados (con una Categoria de la taxonomía) o bien en la lista de omitidos (con un motivo de omisión no vacío y legible), nunca en ambas ni en ninguna.

**Validates: Requirements 9.3**

### Property 17: Envolvente de respuesta consistente

*Para cualquier* ejecución exitosa, la respuesta cumple la estructura `{"status": "ok", "data": {...}, "message": "..."}`; *para cualquier* ejecución fallida, la respuesta cumple la estructura `{"status": "error", "detail": "...", "code": "ERROR_CODE"}` y no se aplica ningún cambio de categorización a los correos.

**Validates: Requirements 9.1, 9.2**

### Property 18: Filtro por Categoria

*Para cualquier* lista de correos con Categorias asignadas y cualquier Categoria seleccionada en el filtro, la vista filtrada contiene exactamente los correos cuya Categoria asignada coincide con la seleccionada, y queda vacía cuando ningún correo coincide.

**Validates: Requirements 8.2, 8.9**

## Error Handling

El manejo de errores sigue el principio **fail-soft por correo, fail-safe global**: un problema con un correo individual nunca debe detener el lote; un problema que invalida toda la operación (credenciales, indisponibilidad total) aborta sin mutar nada y devuelve un código de error.

### Errores por correo (no detienen el lote)

| Situación | Manejo | Requisito |
|---|---|---|
| IA expira (30s), error o respuesta sin Categoria | Asignar "Otro" (fallback), registrar log sin credenciales, marcar para reintento, continuar | 1.7, 2.5, 2.6, 6.4 |
| IA retorna Categoria fuera de la taxonomía | `normalize_category` -> "Otro", continuar | 1.8, 2.3 |
| JSON inválido del Motor_IA | Asignar "Otro", continuar el lote, log sin credenciales | 6.4 |
| Proveedor no logra aplicar la Categoria | Conservar el correo sin cambios, registrar en `skipped` con id+Categoria | 4.5 |
| No se conservan categorías existentes tras 3 intentos (Outlook) | Cancelar la nueva Categoria, dejar el correo sin cambios, `CATEGORY_APPLY_FAILED` para ese correo | 3.5 |
| Persistencia falla tras 3 reintentos | Dejar el correo no categorizado, indicar error, continuar con los demás | 1.9 |

### Errores globales (abortan sin mutar correos)

| Situación | Código | HTTP | Requisito |
|---|---|---|---|
| Proveedor especificado no conectado | `PROVIDER_NOT_CONNECTED` | 401 | 7.3, 9.6 |
| Solicitud con operación destructiva | `OPERATION_NOT_ALLOWED` | 400 | 4.4 |
| Gemini y Ollama inaccesibles (conserva Categorias previas) | `AI_UNAVAILABLE` | 503 | 6.2 |
| Límite de peticiones del Motor_IA | `RATE_LIMITED` (+`retry_after` s) | 429 | 6.5 |
| `Credential_Resolver` sin credenciales válidas | `PROVIDER_CREDENTIALS_ERROR` | 401 | 7.7 |
| Servicio de correo del proveedor no responde | `PROVIDER_UNAVAILABLE` | 502 | 7.8 |
| Nombre de Categoria inválido (vacío / >255) | `INVALID_CATEGORY` | 400 | 3.6 |
| Proveedor inválido en corrección | `INVALID_PROVIDER` | 400 | 9.6 |
| Falla de persistencia (corrección) | Conservar Categoria aplicada en el proveedor, log, aviso "no guardado" | 8.4 |

### Casos de degradación controlada

- **Indicador de progreso no disponible (1.6)**: la categorización continúa hasta completarse independientemente del estado del indicador.
- **Estado de conexión no verificable (9.5)**: si la validación del parámetro de proveedor no es concluyente, se continúa aplicando el comportamiento por defecto sobre todos los proveedores conectados.
- **Fallback de IA (6.1, 6.6)**: errores transitorios de Gemini se reintentan hasta 3 veces; tras rate limit/timeout/agotamiento se conmuta a Ollama. La lógica de conmutación reside en `ai_engine._ask_ai`.

### Seguridad

- Los logs nunca incluyen credenciales ni tokens (Req 6.4 y estándar del proyecto). El `access_token` solo viaja en cabeceras hacia el proveedor.
- El endpoint `/categorization/run` y `/categorization/correct` aplican `@limiter.limit("15/minute")` (slowapi), alineado con el rate limiting de endpoints de IA del proyecto.
- Validación de entradas: `provider`, `max_emails<=100`, `category` contra la taxonomía, `operations` vacío.
- No hay operaciones destructivas en esta funcionalidad; las que el usuario pudiera solicitar se rechazan explícitamente (Req 4.1, 4.4).

## Testing Strategy

Enfoque dual: **tests de propiedades** (Hypothesis, ya en uso en el proyecto) para los invariantes universales, y **tests de ejemplo/integración** (pytest) para ejemplos concretos, casos límite, mapeos de error y renderizado de UI.

### Property-Based Testing

- **Librería**: `hypothesis` (ya presente en `tests/`, p. ej. `test_quick_actions_properties.py`). No se implementa PBT desde cero.
- **Iteraciones**: mínimo 100 por test de propiedad (`@settings(max_examples=100)`).
- **Una sola prueba por propiedad** de la sección Correctness Properties.
- **Etiqueta** en cada test referenciando la propiedad del diseño, con el formato:
  `# Feature: email-categorization, Property {n}: {texto de la propiedad}`
- **Mocks**: el Motor_IA y el `EmailProvider` (Microsoft Graph) se simulan para mantener las propiedades puras, rápidas y deterministas. La persistencia usa una `cache.db` temporal por test.

Mapa de propiedades a módulos bajo prueba:

| Propiedad | Módulo / función | Generadores principales |
|---|---|---|
| 1 Selección por defecto | `CategorizationService.resolve_target_provider` | conjuntos aleatorios de proveedores conectados |
| 2 Scoping + atribución | `CategorizationService.categorize_inbox` (proveedor mock) | inbox + provider_id |
| 3 Normalización | `taxonomy.normalize_category` | cadenas arbitrarias + variantes de la taxonomía |
| 4 Totalidad y pertenencia | `categorize_inbox` / `AICategorizer` | lotes de correos |
| 5 Fallback "Otro" | `AICategorizer.categorize_batch` (IA mock con fallos) | lotes con fallos intercalados |
| 6 Validación de nombre | `taxonomy.is_applicable_name` / `apply_category` | nombres vacíos/espacios/>255 |
| 7 Idempotente y no destructiva | aplicación sobre modelo de conjunto de categorías | conjunto previo + categoría |
| 8 Solo etiquetado | `categorize_inbox` con proveedor espía | inbox aleatorio |
| 9 Rechazo destructivo | `reject_destructive` / endpoint | listas de operaciones |
| 10 Reutilización | `categorize_inbox` con contador de IA | inbox + subconjunto preclasificado |
| 11 Round-trip persistencia | `save_classifications`/`get_classifications` | (email_id, provider_id, category) |
| 12 Aislamiento por proveedor | `get_classifications` | clasificaciones multi-proveedor |
| 13 Unicidad por combinación | `save_classifications` | guardados repetidos de la misma clave |
| 14 Lectura no crea | `get_classifications` | claves inexistentes |
| 15 Límite de tasa | `AICategorizer` (rate limiter) | secuencias de llegadas |
| 16 Partición | `categorize_inbox` | lotes con éxitos+fallos |
| 17 Envolvente de respuesta | router `/categorization/run` (TestClient) | escenarios ok/error |
| 18 Filtro | lógica de filtrado del panel / helper | listas con categorías variadas |

### Unit & Integration Tests (ejemplos y casos límite)

- **Edge cases** (del prework): 1.9 reintentos de persistencia; 3.5 reintentos de Graph; 4.5 fallo de aplicación; 5.7 atomicidad ante fallo de guardado; 6.2 `AI_UNAVAILABLE`; 6.6 conteo de reintentos; 7.7 fallo de credenciales; 7.8 indisponibilidad del proveedor; 8.4 fallo de persistencia tras aplicar; 9.5 estado no verificable.
- **Ejemplos de integración**: 3.1/3.3 aplicación de categoría nativa de Microsoft con Graph mockeado; 6.1 fallback Gemini→Ollama; 6.5 forma de `RATE_LIMITED`; 7.1 cableado del `Credential_Resolver`; 7.3/9.6 respuestas de proveedor no conectado/ inválido; 9.4 orden de validación.
- **Tests de componente frontend** (`Panel_Categorias`): 8.1 insignia única; 8.3 corrección de un clic; 8.5 cero configuración; 8.6 estado "Sin categorizar"; 8.8 actualización de insignia y feedback de éxito; 1.4 indicador de progreso no bloqueante.
- **Verificación estructural** (7.4): asegurar que el `Sistema_Categorizacion` no importa `OutlookProvider`/`GmailProvider` directamente, solo la interfaz vía `registry`.

### Equilibrio de pruebas

Las propiedades cubren la corrección universal (normalización, idempotencia, round-trips, particiones, scoping, límites). Los tests de ejemplo se reservan para flujos concretos, mapeos de error y UI, evitando duplicar lo que las propiedades ya garantizan a través de la aleatorización.
