# Documento de Diseño — Drive Enhanced

## Resumen de Investigación

- **`frontend/src/components/DrivePanel.jsx`**: Tabla de archivos con columnas (tipo, nombre, tamaño, modificado, acción). Botones: recargar, buscar duplicados, auto-organizar, eliminar duplicados. Sin búsqueda, sin filtros, sin paginación, sin vista previa.
- **`app/drive_service.py`**: `list_files(creds, query, max_results)`, `delete_file(creds, file_id)`, `get_file_metadata(creds, file_id)`. No tiene paginación ni permisos.
- **`app/main.py`**: `GET /drive/files`, `GET /drive/duplicates`, `POST /drive/auto-organize`. Sin filtros avanzados.

## Panorama General

Se mejora el panel de Drive con: búsqueda con filtros avanzados, vista de tarjetas alternativa, vista previa lateral de archivos, información de compartición, y paginación. El backend se extiende con soporte de paginación y metadatos adicionales.

```mermaid
graph TD
    A[DrivePanel mejorado] --> B[Barra de búsqueda + filtros]
    A --> C[Toggle tabla/tarjetas]
    A --> D[Lista de archivos paginada]
    A --> E[Vista previa lateral]
    B --> F[GET /drive/files?q=...&type=...&date=...]
    D --> G[Paginación con nextPageToken]
    E --> H[iframe Google Drive preview]
    D -->|click archivo| E
```

## Arquitectura

### Backend (2 archivos modificados)

1. **`app/drive_service.py`** (modificado) — Paginación, filtros avanzados, permisos.
2. **`app/main.py`** (modificado) — Endpoint mejorado con parámetros de filtro y paginación.

### Frontend (2 archivos nuevos, 2 modificados)

1. **`FilePreviewPanel.jsx`** (nuevo) — Panel lateral de vista previa.
2. **`FileCard.jsx`** (nuevo) — Componente de tarjeta de archivo.
3. **`DrivePanel.jsx`** (modificado) — Búsqueda, filtros, toggle vista, paginación.
4. **`styles.css`** (modificado) — Estilos de tarjetas, preview, filtros.

## Componentes e Interfaces

### 1. Drive Service mejorado (`app/drive_service.py`)

```python
def list_files_paginated(credentials, query: str = "", max_results: int = 20,
                         page_token: str = "", mime_type: str = "",
                         date_after: str = "") -> dict:
    """Lista archivos con paginación y filtros."""
    # Retorna: {files: [...], nextPageToken, totalEstimate}

def get_file_permissions(credentials, file_id: str) -> list[dict]:
    """Obtiene permisos de un archivo."""
    # Retorna: [{email, role, type}]

def get_drive_about(credentials) -> dict:
    """Obtiene info de cuota del Drive."""
    # Retorna: {used_bytes, total_bytes}
```

### 2. Endpoint mejorado (`app/main.py`)

```python
# GET /drive/files?query=&max_results=20&page_token=&mime_type=&date_after=
# GET /drive/file/{file_id}/permissions
# GET /drive/about
```

### 3. FilePreviewPanel (`frontend/src/components/FilePreviewPanel.jsx`)

```jsx
// Props
{
  file: DriveFile | null,
  onClose: () => void,
}
// Muestra iframe para Google Docs/Sheets/Slides/PDF, <img> para imágenes,
// o fallback con icono + "Abrir en Drive"
```

### 4. FileCard (`frontend/src/components/FileCard.jsx`)

```jsx
// Props
{
  file: DriveFile,
  selected: boolean,
  onSelect: () => void,
  onClick: () => void,
  onDelete: () => void,
}
```

## Modelos de Datos

### DriveFile extendido

```python
{
    "id": "...",
    "name": "...",
    "mimeType": "...",
    "size": "...",
    "modifiedTime": "...",
    "owners": [{"displayName": "...", "emailAddress": "..."}],
    "shared": true,
    "webViewLink": "...",
    "thumbnailLink": "...",
    "permissions": [{"email": "...", "role": "reader|writer|owner"}]
}
```

## Propiedades de Corrección

### Propiedad 1: Paginación retorna archivos distintos
*Para cualquier* dos páginas consecutivas, los IDs de archivos no se repiten.

### Propiedad 2: Filtro de tipo MIME es correcto
*Para cualquier* filtro de tipo MIME, todos los archivos retornados tienen ese tipo.

### Propiedad 3: Toggle de vista preserva datos
*Para cualquier* lista de archivos, alternar entre tabla y tarjetas no cambia los datos ni los filtros.

### Propiedad 4: Preferencia de vista persiste
*Para cualquier* cambio de vista, la preferencia se guarda en localStorage y se restaura al recargar.

## Manejo de Errores

| Situación | Comportamiento |
|-----------|---------------|
| Archivo sin preview disponible | Mostrar icono + botón "Abrir en Drive" |
| API de permisos falla | Ocultar sección de compartición, log error |
| Paginación con token inválido | Reiniciar a primera página |
| Usuario no autenticado | HTTP 401 |

## Estrategia de Testing

### Tests de Propiedades
- P1: Archivos distintos entre páginas (100 iteraciones)
- P2: Filtro MIME correcto (100 iteraciones)
- P3: Toggle preserva datos (100 iteraciones)
- P4: Persistencia de preferencia (100 iteraciones)

### Tests Unitarios
- `list_files_paginated` con filtros combinados
- `get_file_permissions` con archivo no compartido
- FilePreviewPanel con distintos tipos MIME
- FileCard renderiza correctamente
