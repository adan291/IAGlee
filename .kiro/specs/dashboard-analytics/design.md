# Documento de Diseño — Dashboard Analytics

## Resumen de Investigación

- **`frontend/src/App.jsx`**: Dashboard actual con 4 `stat-card` (correos, archivos, duplicados, agentes). Se expandirá con gráficos y métricas.
- **`app/cache.py`**: SQLite con tablas `tokens`, `email_cache`, `classifications`. Se añadirá tabla `ai_activity_log`.
- **`app/main.py`**: No tiene endpoints de analytics. Se crearán nuevos.
- **`frontend/src/styles.css`**: Variables CSS y sistema de diseño existente. Los gráficos usarán colores del tema.

## Panorama General

El dashboard se transforma de 4 tarjetas estáticas a un centro de analíticas con métricas dinámicas, gráficos de tendencia, distribución por categoría, y resumen de actividad de IA. Se usa una librería de gráficos ligera (Chart.js via react-chartjs-2) para las visualizaciones.

```mermaid
graph TD
    A[Dashboard] --> B[Tarjetas de métricas mejoradas]
    A --> C[Gráfico de actividad de correo - barras]
    A --> D[Distribución por categoría - dona]
    A --> E[Resumen de actividad IA - timeline]
    A --> F[Métricas de espacio Drive - barra progreso]
    B --> G[GET /analytics/summary]
    C --> G
    D --> G
    E --> H[GET /analytics/ai-activity]
    F --> I[GET /analytics/drive-usage]
```

## Arquitectura

### Backend (1 archivo nuevo, 2 modificados)

1. **`app/analytics_service.py`** (nuevo) — Calcula métricas, tendencias y estadísticas.
2. **`app/cache.py`** (modificado) — Nueva tabla `ai_activity_log`.
3. **`app/main.py`** (modificado) — Nuevos endpoints `/analytics/*`.

### Frontend (1 archivo nuevo, 2 modificados)

1. **`DashboardPanel.jsx`** (nuevo) — Componente con gráficos y métricas.
2. **`App.jsx`** (modificado) — Integra `DashboardPanel` en lugar de las stat-cards actuales.
3. **`styles.css`** (modificado) — Estilos de gráficos y tarjetas mejoradas.

### Dependencia nueva
- `react-chartjs-2` + `chart.js` para gráficos (ligero, ~60KB gzipped).

## Componentes e Interfaces

### 1. Analytics Service (`app/analytics_service.py`)

```python
def get_summary(credentials) -> dict:
    """Retorna métricas resumidas del workspace."""
    # {unread_count, classified_today, organized_week, ai_actions_count, email_trend}

def get_email_distribution(credentials) -> dict:
    """Retorna distribución de correos por categoría."""
    # {categories: [{name, count, percentage}]}

def get_ai_activity(limit: int = 10) -> list[dict]:
    """Retorna últimas acciones de IA desde ai_activity_log."""
    # [{type, items_processed, timestamp, result, details}]

def get_drive_usage(credentials) -> dict:
    """Retorna uso de espacio en Drive."""
    # {used_bytes, total_bytes, by_type: [{type, bytes, count}]}

def log_ai_activity(action_type: str, items_processed: int,
                    result: str, details: dict) -> None:
    """Registra una acción de IA en el log."""
```

### 2. Endpoints (`app/main.py`)

```python
# GET /analytics/summary     → métricas resumidas
# GET /analytics/ai-activity  → últimas acciones de IA
# GET /analytics/drive-usage  → uso de espacio en Drive
```

### 3. DashboardPanel (`frontend/src/components/DashboardPanel.jsx`)

```jsx
// Props
{ addToast: (msg, type) => void }

// Secciones:
// 1. Tarjetas de métricas (fila superior)
// 2. Gráfico de barras - actividad de correo por día (7 días)
// 3. Gráfico de dona - distribución por categoría
// 4. Timeline - actividad de IA reciente
// 5. Barra de progreso - espacio en Drive
```

## Modelos de Datos

### Tabla `ai_activity_log` (SQLite)

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `id` | INTEGER PK | Auto-increment |
| `action_type` | TEXT | classify, organize, clean, label, custom |
| `items_processed` | INTEGER | Número de items |
| `result` | TEXT | success, partial, error |
| `details` | TEXT | JSON con detalles |
| `created_at` | TEXT | ISO timestamp |

## Propiedades de Corrección

### Propiedad 1: Métricas de resumen son no negativas
*Para cualquier* estado del workspace, todos los contadores en el summary deben ser >= 0.

### Propiedad 2: Distribución por categoría suma 100%
*Para cualquier* conjunto de clasificaciones, la suma de porcentajes debe ser 100% (±0.1 por redondeo).

### Propiedad 3: Log de actividad IA es FIFO
*Para cualquier* secuencia de acciones logueadas, `get_ai_activity(limit=N)` retorna las N más recientes en orden descendente por timestamp.

### Propiedad 4: Uso de Drive no excede total
*Para cualquier* respuesta de drive_usage, `used_bytes <= total_bytes`.

## Manejo de Errores

| Situación | Comportamiento |
|-----------|---------------|
| API de Gmail no disponible | Métricas de correo muestran "No disponible" |
| API de Drive no disponible | Métricas de Drive muestran "No disponible" |
| Caché vacía | Gráficos muestran estado vacío con mensaje |
| Usuario no autenticado | HTTP 401 |

## Estrategia de Testing

### Tests de Propiedades
- P1: Métricas no negativas (100 iteraciones)
- P2: Distribución suma 100% (100 iteraciones)
- P3: FIFO del log (100 iteraciones)
- P4: Uso Drive ≤ total (100 iteraciones)

### Tests Unitarios
- `log_ai_activity` persiste correctamente
- `get_summary` con caché vacía
- Gráficos renderizan sin datos
- Tarjetas muestran tendencia correcta
