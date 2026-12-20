# Documento de Diseño — Smart Search

## Resumen de Investigación

- **`app/main.py`**: Endpoints separados `GET /gmail/emails?query=` y `GET /drive/files?query=`. Se creará un endpoint unificado.
- **`app/gmail_service.py`**: `list_emails(creds, query, max_results, page_token)` ya soporta queries de Gmail.
- **`app/drive_service.py`**: `list_files(creds, query, max_results)` ya soporta queries de Drive.
- **`frontend/src/App.jsx`**: Barra de comandos existente con input + botón "Ejecutar". Se reemplazará con la búsqueda unificada.
- **`frontend/src/components/GmailPanel.jsx`**: Tiene su propia búsqueda local. Se mantendrá pero se integrará con la búsqueda global.

## Panorama General

La búsqueda unificada reemplaza la barra de comandos actual con un componente de búsqueda que consulta Gmail y Drive simultáneamente, muestra resultados agrupados en un dropdown, y permite acciones rápidas sobre los resultados.

```mermaid
graph TD
    A[SearchBar input] -->|debounce 300ms| B[GET /search?q=...]
    B --> C[gmail_service.list_emails]
    B --> D[drive_service.list_files]
    C --> E[Resultados unificados]
    D --> E
    E --> F[Dropdown con resultados agrupados]
    F -->|click correo| G[Abrir EmailDetailPanel]
    F -->|click archivo| H[Abrir en Drive]
    F -->|acción rápida| I[Ejecutar acción + toast]
```

## Arquitectura

### Backend (1 archivo nuevo, 1 modificado)

1. **`app/search_service.py`** (nuevo) — Coordina búsquedas paralelas en Gmail y Drive.
2. **`app/main.py`** (modificado) — Nuevo endpoint `GET /search`.

### Frontend (1 archivo nuevo, 2 modificados)

1. **`SearchBar.jsx`** (nuevo) — Componente de búsqueda unificada con dropdown de resultados.
2. **`App.jsx`** (modificado) — Reemplaza la barra de comandos con `SearchBar`.
3. **`styles.css`** (modificado) — Estilos del dropdown y resultados.

## Componentes e Interfaces

### 1. Search Service (`app/search_service.py`)

```python
from concurrent.futures import ThreadPoolExecutor

def unified_search(credentials, query: str, max_per_source: int = 5) -> dict:
    """Busca simultáneamente en Gmail y Drive."""
    # Retorna: {emails: [...], files: [...], total_emails, total_files}

def build_gmail_query(query: str, filters: dict) -> str:
    """Construye query de Gmail con filtros (date, has:attachment, etc.)."""

def build_drive_query(query: str, filters: dict) -> str:
    """Construye query de Drive con filtros (mimeType, modifiedTime, etc.)."""
```

### 2. Endpoint (`app/main.py`)

```python
# GET /search?q=texto&source=all|gmail|drive&date_range=7d|30d|90d&has_attachment=true
@app.get("/search")
def search(q: str, source: str = "all", date_range: str = "",
           has_attachment: bool = False):
    # Retorna {"status": "ok", "data": {emails, files, total_emails, total_files}}
```

### 3. SearchBar (`frontend/src/components/SearchBar.jsx`)

```jsx
// Props
{
  onEmailSelect: (emailId) => void,  // navegar a correo
  onFileSelect: (fileId) => void,    // abrir archivo
  addToast: (msg, type) => void,
}

// Estado
{
  query: string,
  results: { emails: [], files: [] },
  loading: boolean,
  showDropdown: boolean,
  selectedIndex: number,           // navegación por teclado
  recentSearches: string[],        // localStorage
  filters: { source, dateRange, hasAttachment },
}
```

## Modelos de Datos

### Resultado de búsqueda unificada

```python
{
    "emails": [
        {"id": "msg1", "subject": "...", "from": "...", "snippet": "...", "date": "..."}
    ],
    "files": [
        {"id": "file1", "name": "...", "mimeType": "...", "modifiedTime": "...", "size": "..."}
    ],
    "total_emails": 42,
    "total_files": 15
}
```

## Propiedades de Corrección

### Propiedad 1: Búsqueda retorna resultados de ambas fuentes
*Para cualquier* query no vacía, el endpoint `/search` con `source=all` debe retornar un objeto con campos `emails` y `files`, ambos arrays (posiblemente vacíos), y `total_emails` y `total_files` como enteros >= 0.

### Propiedad 2: Filtro de fuente respetado
*Para cualquier* query y source en `["gmail", "drive"]`, el endpoint debe retornar resultados solo de la fuente indicada (la otra debe ser array vacío con total 0).

### Propiedad 3: Búsquedas recientes son FIFO con límite
*Para cualquier* secuencia de búsquedas, el array de recientes en localStorage nunca debe exceder 20 elementos, y las más recientes deben estar primero.

### Propiedad 4: Debounce previene llamadas excesivas
*Para cualquier* secuencia de caracteres escritos con menos de 300ms entre ellos, solo debe ejecutarse una llamada API (la última).

## Manejo de Errores

| Situación | Comportamiento |
|-----------|---------------|
| Gmail API falla | Retorna resultados solo de Drive, con `emails: []` y error en log |
| Drive API falla | Retorna resultados solo de Gmail, con `files: []` y error en log |
| Ambas APIs fallan | HTTP 503, mensaje descriptivo |
| Query vacía | Retorna búsquedas recientes, sin llamar APIs |
| Usuario no autenticado | HTTP 401 |

## Estrategia de Testing

### Tests de Propiedades (hypothesis / fast-check)
- P1: Resultados de ambas fuentes (100 iteraciones)
- P2: Filtro de fuente (100 iteraciones)
- P3: FIFO de búsquedas recientes (100 iteraciones)
- P4: Debounce (100 iteraciones)

### Tests Unitarios
- `build_gmail_query` con distintos filtros
- `build_drive_query` con distintos filtros
- Navegación por teclado en dropdown
- Acciones rápidas sobre resultados
