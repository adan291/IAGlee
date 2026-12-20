# Plan de Implementación: Drive Enhanced

## Resumen

Mejorar el panel de Drive con vista previa, búsqueda con filtros, vista de tarjetas, información de compartición, y paginación.

## Tareas

- [ ] 1. Extender backend de Drive
  - [ ] 1.1 Implementar `list_files_paginated` en `app/drive_service.py`
    - Paginación con nextPageToken, filtros por mime_type y date_after
    - _Requisitos: 2.2, 2.3, 5.1_

  - [ ] 1.2 Implementar `get_file_permissions` en `app/drive_service.py`
    - Obtener permisos de un archivo via API
    - _Requisitos: 4.1, 4.2, 4.3_

  - [ ] 1.3 Implementar `get_drive_about` en `app/drive_service.py`
    - Cuota de Drive (used_bytes, total_bytes)
    - _Requisitos: 5.1 (dashboard-analytics lo usará también)_

  - [ ]* 1.4 Test de propiedad: paginación retorna archivos distintos (P1)
    - **Valida: Requisito 5.1**

  - [ ]* 1.5 Test de propiedad: filtro MIME correcto (P2)
    - **Valida: Requisito 2.2**

- [ ] 2. Actualizar endpoints en `app/main.py`
  - GET /drive/files con parámetros: page_token, mime_type, date_after
  - GET /drive/file/{id}/permissions
  - GET /drive/about
  - _Requisitos: 2.3, 4.2, 5.1_

- [ ] 3. Checkpoint — Verificar backend Drive

- [ ] 4. Crear componente `FilePreviewPanel.jsx`
  - iframe para Google Docs/Sheets/Slides/PDF
  - `<img>` para imágenes
  - Fallback con icono + "Abrir en Drive"
  - Botón cerrar, Escape para cerrar
  - _Requisitos: 1.1, 1.2, 1.3, 1.4_

- [ ] 5. Crear componente `FileCard.jsx`
  - Icono/thumbnail, nombre truncado, tamaño, fecha, propietario
  - Indicador de compartición
  - Checkbox para selección
  - _Requisitos: 3.2, 4.1_

- [ ] 6. Actualizar `DrivePanel.jsx`
  - [ ] 6.1 Añadir barra de búsqueda con filtros
    - Campo de texto + dropdowns: tipo, fecha, tamaño
    - _Requisitos: 2.1, 2.2, 2.3, 2.4_

  - [ ] 6.2 Implementar toggle tabla/tarjetas
    - Botón toggle, persistir preferencia en localStorage
    - _Requisitos: 3.1, 3.3, 3.4_

  - [ ] 6.3 Implementar paginación
    - Botones Anterior/Siguiente con pageToken
    - _Requisitos: 5.1, 5.2, 5.3_

  - [ ] 6.4 Integrar FilePreviewPanel
    - Click en archivo abre panel lateral
    - _Requisitos: 1.1_

  - [ ] 6.5 Integrar información de compartición
    - Indicador visual + click para ver permisos
    - _Requisitos: 4.1, 4.2_

  - [ ]* 6.6 Test de propiedad: toggle preserva datos (P3)
    - **Valida: Requisito 3.3**

  - [ ]* 6.7 Test de propiedad: preferencia de vista persiste (P4)
    - **Valida: Requisito 3.4**

- [ ] 7. Actualizar `frontend/src/api.js`
  - Añadir parámetros de filtro y paginación a `getFiles`
  - Añadir `getFilePermissions(fileId)`, `getDriveAbout()`

- [ ] 8. Añadir estilos en `styles.css`
  - Estilos para tarjetas, preview panel, filtros, toggle

- [ ] 9. Checkpoint final — Verificar integración completa

## Notas

- Tareas con `*` son opcionales para MVP
- La vista previa usa URLs de Google Drive (no descarga archivos)
- La paginación sigue el mismo patrón que Gmail
