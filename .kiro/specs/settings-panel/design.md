# Documento de Diseño — Settings Panel

## Resumen de Investigación

- **`frontend/src/App.jsx`**: Header con AIStatusBadge y botón "Desconectar". Sin panel de configuración.
- **`app/main.py`**: `GET /ai/status`, `POST /ai/reset`. No hay endpoints de configuración.
- **`app/cache.py`**: SQLite con tokens, email_cache, classifications.
- **`app/auth.py`**: OAuth con Google. Tokens en SQLite.
- **`app/ai_engine.py`**: Gemini + Ollama con fallback. Config desde .env.

## Panorama General

Panel de configuración accesible desde el header con 4 secciones: Cuenta, IA, Preferencias, Datos.

```mermaid
graph TD
    A[Header ⚙️] --> B[SettingsPanel]
    B --> C[Tab Cuenta]
    B --> D[Tab IA]
    B --> E[Tab Preferencias]
    B --> F[Tab Datos]
    C --> G[Info Google + Desconectar]
    D --> H[GET /ai/status + POST /ai/config]
    E --> I[localStorage - tema, densidad]
    F --> J[GET /cache/stats + DELETE /cache/*]
```

## Arquitectura

### Backend (1 archivo nuevo, 1 modificado)

1. **`app/settings_service.py`** (nuevo) — Gestión de configuración de IA y estadísticas de caché.
2. **`app/main.py`** (modificado) — Nuevos endpoints `/settings/*`.

### Frontend (1 archivo nuevo, 2 modificados)

1. **`SettingsPanel.jsx`** (nuevo) — Panel de configuración con pestañas.
2. **`App.jsx`** (modificado) — Integra botón de settings y panel.
3. **`styles.css`** (modificado) — Estilos del panel, formularios, tema oscuro.

## Componentes e Interfaces

### 1. Settings Service (`app/settings_service.py`)

```python
def get_cache_stats() -> dict:
    """Retorna estadísticas de la caché SQLite."""
    # {db_size_bytes, token_count, email_cache_count, classification_count}

def clear_email_cache() -> dict:
    """Limpia la caché de correos."""

def clear_classifications() -> dict:
    """Limpia las clasificaciones."""

def clear_all_cache() -> dict:
    """Limpia toda la caché excepto tokens."""

def export_user_data(credentials) -> dict:
    """Exporta clasificaciones y configuración del usuario."""

def update_ai_config(provider: str, gemini_key: str = "",
                     ollama_url: str = "") -> dict:
    """Actualiza la configuración del proveedor de IA en runtime."""
```

### 2. Endpoints (`app/main.py`)

```python
# GET  /settings/cache-stats     → estadísticas de caché
# DELETE /settings/cache/emails  → limpiar caché de correos
# DELETE /settings/cache/classifications → limpiar clasificaciones
# DELETE /settings/cache/all     → limpiar todo
# GET  /settings/export          → exportar datos del usuario
# POST /settings/ai-config       → actualizar config de IA
# GET  /settings/account         → info de cuenta Google
```

### 3. SettingsPanel (`frontend/src/components/SettingsPanel.jsx`)

```jsx
// Props
{ open: boolean, onClose: () => void, addToast: (msg, type) => void }

// Tabs: Cuenta | IA | Preferencias | Datos
// Cuenta: email, foto, permisos, botones desconectar/reconectar
// IA: provider activo, status, API key (masked), Ollama URL, switch provider
// Preferencias: tema (claro/oscuro/sistema), densidad, items por página
// Datos: stats de caché, botones limpiar, exportar
```

## Modelos de Datos

### Preferencias (localStorage)

```javascript
// Clave: "user_preferences"
{
  "theme": "light" | "dark" | "system",
  "density": "compact" | "normal" | "spacious",
  "itemsPerPage": 20,
}
```

### Cache Stats

```python
{
    "db_size_bytes": 1048576,
    "token_count": 1,
    "email_cache_count": 150,
    "classification_count": 85
}
```

## Propiedades de Corrección

### Propiedad 1: Preferencias persisten round-trip
*Para cualquier* preferencia válida, guardar y leer de localStorage produce un objeto equivalente.

### Propiedad 2: Tema se aplica inmediatamente
*Para cualquier* cambio de tema, las variables CSS se actualizan sin recargar la página.

### Propiedad 3: Limpieza de caché reduce contadores
*Para cualquier* operación de limpieza, los contadores de cache_stats deben ser menores o iguales que antes.

### Propiedad 4: API key se enmascara en la UI
*Para cualquier* API key mostrada en la UI, solo los últimos 4 caracteres son visibles.

## Manejo de Errores

| Situación | Comportamiento |
|-----------|---------------|
| Cambio de provider falla | Toast error, mantener provider actual |
| API key inválida | Validar con test request, toast error si falla |
| Limpieza de caché falla | Toast error, no cambiar stats |
| Export falla | Toast error |
| localStorage lleno | Toast warning, no persistir preferencia |

## Estrategia de Testing

### Tests de Propiedades
- P1: Preferencias round-trip (100 iteraciones)
- P2: Tema inmediato (100 iteraciones)
- P3: Limpieza reduce contadores (100 iteraciones)
- P4: API key enmascarada (100 iteraciones)

### Tests Unitarios
- `get_cache_stats` con DB vacía
- `clear_email_cache` limpia solo correos
- `export_user_data` incluye clasificaciones
- SettingsPanel renderiza todas las tabs
- Tema oscuro aplica variables CSS correctas
