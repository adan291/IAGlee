# Plan de Implementación: Smart Search

## Resumen

Implementar búsqueda unificada Gmail+Drive con autocompletado, filtros contextuales, resultados agrupados y acciones rápidas.

## Tareas

- [ ] 1. Crear módulo de búsqueda backend `app/search_service.py`
  - [ ] 1.1 Implementar `unified_search(credentials, query, max_per_source)`
    - Buscar en Gmail y Drive en paralelo con `ThreadPoolExecutor`
    - Retornar `{emails, files, total_emails, total_files}`
    - _Requisitos: 1.1, 1.3_

  - [ ] 1.2 Implementar `build_gmail_query` y `build_drive_query`
    - Construir queries con filtros (date_range, has_attachment, source)
    - _Requisitos: 3.1, 3.2_

  - [ ]* 1.3 Test de propiedad: resultados de ambas fuentes (P1)
    - Verificar que con source=all se retornan ambos arrays y totales >= 0
    - **Valida: Requisito 1.1**

  - [ ]* 1.4 Test de propiedad: filtro de fuente respetado (P2)
    - Verificar que con source=gmail solo hay emails, con source=drive solo files
    - **Valida: Requisito 3.1**

- [ ] 2. Crear endpoint `GET /search` en `app/main.py`
  - Parámetros: q, source, date_range, has_attachment
  - Rate limiting, autenticación, respuesta consistente
  - _Requisitos: 1.3, 3.2, 3.3_

- [ ] 3. Checkpoint — Verificar backend de búsqueda
  - Ejecutar tests del módulo search_service

- [ ] 4. Crear componente `SearchBar.jsx`
  - [ ] 4.1 Implementar campo de búsqueda con debounce 300ms
    - Input con icono de búsqueda, chips de filtro debajo
    - Debounce de 300ms antes de llamar API
    - _Requisitos: 2.2, 3.1_

  - [ ] 4.2 Implementar dropdown de resultados agrupados
    - Sección "Correos" (max 5) + "Archivos" (max 5) + "Ver todos"
    - Acciones rápidas al hover (archivar, abrir, clasificar)
    - _Requisitos: 1.2, 4.1, 4.2, 4.3_

  - [ ] 4.3 Implementar sugerencias de búsquedas recientes
    - localStorage con máximo 20 búsquedas recientes
    - Mostrar cuando query vacía o al escribir
    - _Requisitos: 1.4, 2.1, 2.3_

  - [ ] 4.4 Implementar navegación por teclado
    - Flechas arriba/abajo, Enter para seleccionar, Escape para cerrar
    - _Requisitos: 5.1, 5.2, 5.3_

  - [ ]* 4.5 Test de propiedad: búsquedas recientes FIFO (P3)
    - Verificar máximo 20 y orden más reciente primero
    - **Valida: Requisito 2.1**

- [ ] 5. Añadir funciones API en `frontend/src/api.js`
  - `search(query, source, dateRange, hasAttachment)`
  - _Requisitos: 1.1_

- [ ] 6. Integrar SearchBar en `App.jsx`
  - Reemplazar barra de comandos con SearchBar
  - Conectar onEmailSelect y onFileSelect con navegación
  - _Requisitos: 1.1_

- [ ] 7. Añadir estilos en `styles.css`
  - Estilos para dropdown, resultados, filtros, sugerencias
  - _Requisitos: 1.2, 3.1_

- [ ] 8. Checkpoint final — Verificar integración completa

## Notas

- Tareas con `*` son opcionales para MVP
- La barra de comandos existente se mantiene como fallback (se puede acceder con Ctrl+Shift+P)
