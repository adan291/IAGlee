# Plan de Implementación: Workspace Hardening

## Resumen

Implementación incremental de cinco mejoras de robustez al AI Workspace Manager: validación de configuración, confirmación de acciones destructivas, manejo de errores en servicios Google, programación del hook de limpieza diaria, y rate limiting en endpoints de IA. Cada tarea construye sobre las anteriores y se valida con tests unitarios y de propiedades.

## Tareas

- [x] 1. Instalar dependencias y configurar entorno de testing
  - Agregar `slowapi`, `apscheduler` a `ai-workspace-manager/requirements.txt`
  - Crear `ai-workspace-manager/requirements-dev.txt` con `hypothesis`, `pytest`, `pytest-asyncio`
  - Agregar `fast-check`, `@testing-library/react`, `@testing-library/jest-dom`, `vitest` como devDependencies en `ai-workspace-manager/frontend/package.json`
  - Agregar script `"test": "vitest --run"` en `ai-workspace-manager/frontend/package.json`
  - _Requisitos: 5.1, 5.2, Estrategia de Testing_

- [x] 2. Validación de configuración al arranque
  - [x] 2.1 Implementar `ConfigurationError` y `validate_config()` en `app/config.py`
    - Definir la clase `ConfigurationError` con campo `missing_vars`
    - Implementar `validate_config()` que verifica `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, y `GEMINI_API_KEY` (solo cuando `AI_PROVIDER == "gemini"`)
    - Invocar `validate_config()` al final de `config.py` para que se ejecute al importar
    - _Requisitos: 1.1, 1.2, 1.3, 1.4, 1.5_

  - [x] 2.2 Test de propiedad: validación de variables críticas según provider
    - **Propiedad 1: Validación de variables críticas según provider**
    - Generar combinaciones aleatorias de presencia/ausencia de cada variable y valores de `AI_PROVIDER`
    - Verificar que `ConfigurationError` se lanza si y solo si falta alguna variable crítica
    - **Valida: Requisitos 1.1, 1.2, 1.3, 1.5**

  - [x] 2.3 Test de propiedad: mensaje de error identifica variables faltantes
    - **Propiedad 2: Mensaje de error identifica todas las variables faltantes**
    - Generar subconjuntos aleatorios de variables faltantes
    - Verificar que el mensaje de `ConfigurationError` contiene el nombre de cada variable faltante
    - **Valida: Requisito 1.4**

- [x] 3. Manejo de errores en servicios de Google API
  - [x] 3.1 Implementar error wrappers en `app/gmail_service.py`
    - Crear clase `GmailServiceError` con campos `operation`, `resource_id`, `status_code`, `hint`
    - Crear función `_handle_google_error()` que analiza códigos HTTP (401→re-auth, 403→scope, 429→cuota)
    - Envolver cada función pública (`list_emails`, `get_email_content`, `apply_label`, `archive_email`, `delete_email`, `get_or_create_label`) con `try/except` y logging
    - _Requisitos: 3.1, 3.3, 3.5, 3.7_

  - [x] 3.2 Implementar error wrappers en `app/drive_service.py`
    - Crear clase `DriveServiceError` con campos `operation`, `resource_id`, `status_code`, `hint`
    - Reutilizar patrón `_handle_google_error()` para Drive
    - Envolver cada función pública (`list_files`, `create_folder`, `move_file`, `delete_file`, `find_duplicates`, `get_or_create_folder`) con `try/except` y logging
    - _Requisitos: 3.2, 3.4, 3.6, 3.8_

  - [x] 3.3 Test de propiedad: errores de servicios Google contienen contexto
    - **Propiedad 6: Errores de servicios Google contienen contexto de operación y recurso**
    - Generar operaciones aleatorias, resource IDs y códigos HTTP (401, 403, 429, 500)
    - Verificar que el error relanzado contiene operación, recurso, y hint apropiado según código HTTP
    - **Valida: Requisitos 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8**

- [x] 4. Checkpoint — Verificar validación de config y error wrappers
  - Ensure all tests pass, ask the user if questions arise.

- [x] 5. Confirmación de acciones destructivas — Backend
  - [x] 5.1 Exponer `get_confirm_deletes()` en `app/steering/loader.py`
    - Agregar función `get_confirm_deletes()` que lee `agent_limits.confirm_deletes` de las reglas
    - _Requisitos: 2.1_

  - [x] 5.2 Implementar flujo de dos pasos en endpoints destructivos de `app/main.py`
    - Modificar endpoints `clean_spam` (vía agente email), `remove_duplicates` (vía agente drive) para aceptar parámetro `confirmed: bool = False`
    - Cuando `confirm_deletes` es `true` y `confirmed` es `false`, retornar preview con `requires_confirmation: true` y lista de items afectados
    - Cuando `confirmed` es `true` o `confirm_deletes` es `false`, ejecutar la eliminación
    - Aplicar a: `POST /agents/email` (task `clean_spam`), `POST /agents/drive` (task `remove_duplicates`)
    - _Requisitos: 2.2, 2.3, 2.4, 2.7_

  - [x] 5.3 Modificar agentes para soportar modo preview
    - Agregar método `_clean_spam_preview()` en `EmailAgent` que retorna items sin eliminar
    - Agregar método `_remove_duplicates_preview()` en `DriveAgent` que retorna duplicados sin eliminar
    - _Requisitos: 2.2, 2.3_

  - [x] 5.4 Test de propiedad: flujo de confirmación de acciones destructivas
    - **Propiedad 3: Flujo de confirmación de acciones destructivas**
    - Generar combinaciones de `confirm_deletes` × `confirmed` × listas aleatorias de items
    - Verificar que la eliminación se ejecuta si y solo si `confirm_deletes` es `false` O `confirmed` es `true`
    - **Valida: Requisitos 2.2, 2.3, 2.4**

  - [x] 5.5 Test de propiedad: lectura de confirm_deletes desde steering rules
    - **Propiedad 4: Lectura de confirm_deletes desde steering rules**
    - Generar YAML aleatorio con `confirm_deletes` true/false
    - Verificar que `get_confirm_deletes()` retorna exactamente el valor del YAML
    - **Valida: Requisito 2.1**

- [x] 6. Confirmación de acciones destructivas — Frontend
  - [x] 6.1 Crear componente `ConfirmDialog.jsx` en `frontend/src/components/`
    - Props: `open`, `title`, `itemCount`, `items`, `onConfirm`, `onCancel`
    - Mostrar cantidad de elementos a eliminar y lista de items
    - Botones de confirmar y cancelar
    - _Requisitos: 2.5, 2.6_

  - [x] 6.2 Integrar `ConfirmDialog` en `AgentsPanel.jsx`
    - Interceptar acciones `clean_spam` y `remove_duplicates` para mostrar diálogo
    - Primera llamada sin `confirmed` para obtener preview, segunda con `confirmed=true` tras confirmación
    - Cancelar aborta sin modificar datos
    - _Requisitos: 2.5, 2.6, 2.7_

  - [x] 6.3 Actualizar `api.js` para soportar parámetro `confirmed`
    - Modificar `runEmailAgent` y `runDriveAgent` para aceptar y enviar `confirmed` en params
    - _Requisitos: 2.2, 2.3_

  - [x] 6.4 Test de propiedad: diálogo de confirmación muestra cantidad de elementos
    - **Propiedad 5: Diálogo de confirmación muestra la cantidad de elementos**
    - Generar listas aleatorias de preview items con fast-check
    - Renderizar `ConfirmDialog` y verificar que el contenido muestra `itemCount`
    - **Valida: Requisito 2.5**

- [x] 7. Checkpoint — Verificar flujo de confirmación end-to-end
  - Ensure all tests pass, ask the user if questions arise.

- [x] 8. Registro y programación del hook de limpieza diaria
  - [x] 8.1 Registrar hook `daily_cleanup` e integrar APScheduler en `app/main.py`
    - Registrar `daily_cleanup` en `hook_engine` para el evento `"daily_cleanup"` en el startup de FastAPI
    - Crear `AsyncIOScheduler` que dispare `hook_engine.trigger("daily_cleanup", ...)` cada 24 horas
    - Agregar shutdown del scheduler en el evento de cierre de FastAPI
    - Mantener el endpoint existente `/hooks/trigger/daily_cleanup` para disparo manual
    - _Requisitos: 4.1, 4.2, 4.3, 4.5_

  - [x] 8.2 Test de propiedad: hook de limpieza diaria ejecuta ambas tareas
    - **Propiedad 7: Hook ejecuta ambas tareas**
    - Mockear agentes y verificar que `daily_cleanup` invoca limpieza de newsletters y detección de duplicados
    - **Valida: Requisito 4.3**

  - [x] 8.3 Test de propiedad: resiliencia del motor de hooks ante fallos
    - **Propiedad 8: Resiliencia de hooks ante fallos**
    - Registrar hooks que lanzan excepciones aleatorias con hypothesis
    - Verificar que `HookEngine.trigger()` registra error en log y no propaga la excepción
    - **Valida: Requisito 4.4**

- [x] 9. Rate limiting en endpoints de IA
  - [x] 9.1 Configurar slowapi y aplicar rate limiting en `app/main.py`
    - Inicializar `Limiter` con `get_remote_address` como key function
    - Agregar exception handler para `RateLimitExceeded` que retorna JSON con `retry_after`
    - Decorar con `@limiter.limit("15/minute")` los endpoints: `/gmail/email/{msg_id}/classify`, `/gmail/auto-organize`, `/drive/auto-organize`, `/agents/email`, `/agents/drive`, `/agents/command`, `/agents/command/plan`, `/command`, `/mcp/execute`
    - _Requisitos: 5.1, 5.2, 5.3, 5.4, 5.5_

  - [x] 9.2 Test de propiedad: rate limiting rechaza peticiones excedentes
    - **Propiedad 9: Rate limiting rechaza peticiones excedentes independientemente del provider**
    - Enviar más de 15 peticiones en un minuto a un endpoint de IA con TestClient
    - Verificar que la petición 16 retorna HTTP 429
    - **Valida: Requisitos 5.2, 5.5**

  - [x] 9.3 Test de propiedad: respuesta de rate limit incluye retry_after
    - **Propiedad 10: Respuesta de rate limit incluye retry_after**
    - Verificar que las respuestas 429 contienen campo `retry_after` con un número positivo
    - **Valida: Requisito 5.3**

- [x] 10. Integración final y wiring
  - [x] 10.1 Verificar que `config.py` se importa antes del arranque de FastAPI
    - Asegurar que `validate_config()` se ejecuta al importar `app.config` en `main.py`
    - Verificar que un fallo de validación impide que la app arranque
    - _Requisitos: 1.1, 1.2, 1.3, 1.4_

  - [x] 10.2 Integrar `ConfirmDialog` en `DrivePanel.jsx` y `GmailPanel.jsx`
    - Agregar diálogo de confirmación para eliminaciones individuales y acciones destructivas en ambos paneles
    - _Requisitos: 2.5, 2.6, 2.7_

  - [x] 10.3 Tests unitarios de integración
    - Verificar que el startup registra el hook `daily_cleanup`
    - Verificar que el scheduler está configurado con intervalo de 24h
    - Verificar que los endpoints específicos tienen rate limiting aplicado
    - Verificar que cancelar el diálogo no dispara API call
    - _Requisitos: 4.1, 4.2, 5.4, 2.6_

- [x] 11. Checkpoint final — Verificar todas las funcionalidades
  - Ensure all tests pass, ask the user if questions arise.

## Notas

- Las tareas marcadas con `*` son opcionales y pueden omitirse para un MVP más rápido
- Cada tarea referencia requisitos específicos para trazabilidad
- Los checkpoints aseguran validación incremental
- Los tests de propiedades validan propiedades universales de corrección del diseño
- Los tests unitarios validan ejemplos específicos y edge cases
- Backend usa `hypothesis` para PBT, frontend usa `fast-check`
