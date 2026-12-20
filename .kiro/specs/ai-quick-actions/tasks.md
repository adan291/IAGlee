# Plan de Implementación: AI Quick Actions

## Resumen

Implementar una barra de acciones rápidas con IA en el panel de Gmail, con tres acciones predefinidas (Limpiar, Auto-etiquetar, Organizar), soporte para acciones personalizadas, y un flujo de vista previa → confirmación → ejecución. El backend expone endpoints dedicados en FastAPI que reutilizan el motor de IA existente; el frontend añade dos componentes nuevos y modifica GmailPanel.

## Tareas

- [x] 1. Crear modelos de datos y lógica core en `app/quick_actions.py`
  - [x] 1.1 Definir modelos Pydantic `QuickActionPlan` y `QuickActionResult`
    - Crear `app/quick_actions.py` con los modelos `QuickActionPlan` (action_type, items, summary) y `QuickActionResult` (processed, succeeded, failed, skipped, details)
    - Implementar función auxiliar `_build_summary(items)` que calcula los contadores del resumen a partir de la lista de items
    - Implementar función auxiliar `_filter_valid_items(raw_items, email_ids)` que filtra items con action válida, reason no vacío, e id presente en los correos de entrada, omitiendo items malformados sin lanzar excepción
    - _Requisitos: 1.1, 2.1, 3.1, 2.6, 4.6_

  - [x] 1.2 Test de propiedad: planes con acciones válidas (P1)
    - **Propiedad 1: Los planes generados contienen acciones válidas**
    - Generar listas aleatorias de emails `{id, subject, from, snippet}` y action_type aleatorio
    - Verificar que todos los items del plan tienen action en `["archive", "delete", "label", "keep"]`, reason no vacío, e id correspondiente a un correo de entrada
    - **Valida: Requisitos 1.1, 2.1, 3.1, 4.3**

  - [x] 1.3 Test de propiedad: resumen refleja contadores correctos (P10)
    - **Propiedad 10: El resumen del plan refleja los contadores correctos**
    - Generar plans aleatorios con items de distintos action types
    - Verificar que `summary.total == len(items)`, y cada contador (`to_archive`, `to_delete`, `to_label`, `to_keep`) coincide con el conteo real de items por tipo
    - **Valida: Requisitos 1.2, 1.4, 3.2**

  - [x] 1.4 Test de propiedad: respuestas malformadas de IA se omiten (P8)
    - **Propiedad 8: Respuestas malformadas de IA se omiten sin romper el plan**
    - Generar mezclas aleatorias de items válidos e inválidos (sin campo action, sin id, tipos incorrectos)
    - Verificar que solo los items válidos se incluyen en el plan y no se lanza excepción
    - **Valida: Requisitos 2.6, 4.6**

- [x] 2. Implementar generadores de planes y ejecución en `app/quick_actions.py`
  - [x] 2.1 Implementar `generate_clean_plan`, `generate_label_plan`, `generate_organize_plan`
    - Cada función obtiene correos via `gmail_service.list_emails`, los resume como `{id, from, subject, snippet}`, envía al Motor IA con el prompt correspondiente, filtra la respuesta con `_filter_valid_items`, y construye el `QuickActionPlan` con `_build_summary`
    - Manejar `RateLimitError` y IA no disponible con errores descriptivos
    - _Requisitos: 1.1, 2.1, 2.4, 3.1, 1.5, 6.1_

  - [x] 2.2 Implementar `generate_custom_plan`
    - Recibe prompt del usuario y action_type, usa `CUSTOM_ACTION_PROMPT` para enviar al Motor IA
    - Filtra respuesta con `_filter_valid_items` y construye el plan
    - _Requisitos: 4.3, 4.6_

  - [x] 2.3 Implementar `execute_plan` con soporte de exclusión
    - Itera los items del plan, salta los que están en `excluded_ids`, ejecuta `archive_email` para "archive", `delete_email` para "delete", `get_or_create_label` + `apply_label` para "label", nada para "keep"
    - Maneja fallos parciales: cada item registra `success` y `error` en details
    - Si alcanza rate limit de Gmail, marca restantes como `skipped`
    - Retorna `QuickActionResult` con contadores consistentes
    - _Requisitos: 1.3, 2.3, 2.5, 3.3, 3.6, 6.2_

  - [x] 2.4 Test de propiedad: ejecución aplica acción correcta por tipo (P2)
    - **Propiedad 2: La ejecución de un plan aplica la acción correcta por tipo**
    - Generar plans aleatorios con items de distintos action types, mockear gmail_service
    - Verificar que se invoca la función correcta para cada tipo de acción
    - **Valida: Requisitos 1.3, 2.3, 3.3**

  - [x] 2.5 Test de propiedad: exclusión de correos respetada (P3)
    - **Propiedad 3: La exclusión de correos se respeta en la ejecución**
    - Generar plans aleatorios + subconjuntos aleatorios de IDs a excluir
    - Verificar que solo se procesan items no excluidos y `skipped` coincide con el número de excluidos presentes en el plan
    - **Valida: Requisito 3.6**

  - [x] 2.6 Test de propiedad: contadores del resultado consistentes (P4)
    - **Propiedad 4: Los contadores del resultado son consistentes**
    - Generar results aleatorios con listas de details `{success: bool}`
    - Verificar que `succeeded + failed + skipped == processed` y `len(details) == processed`
    - **Valida: Requisitos 1.4, 6.2**

- [x] 3. Checkpoint — Verificar lógica backend
  - Ejecutar todos los tests del módulo `quick_actions.py`, asegurar que pasan. Preguntar al usuario si surgen dudas.

- [x] 4. Añadir prompts de IA y función batch en `app/ai_engine.py`
  - [x] 4.1 Añadir prompts `CLEAN_EMAILS_PROMPT`, `AUTO_LABEL_PROMPT`, `CUSTOM_ACTION_PROMPT`
    - Definir las constantes de prompt en `ai_engine.py` según el diseño
    - Implementar `analyze_emails_batch(emails_data, prompt_template, **kwargs)` que envía un lote de correos al Motor IA y parsea la respuesta JSON
    - Manejar JSON inválido en la respuesta retornando lista vacía y registrando en log
    - _Requisitos: 1.1, 2.1, 4.3, 2.6_

- [x] 5. Crear endpoints REST en `app/main.py`
  - [x] 5.1 Definir modelos de request `QuickActionRequest`, `CustomActionRequest`, `ExecutePlanRequest`
    - Añadir los modelos Pydantic para los requests de los endpoints
    - _Requisitos: 4.2, 6.3_

  - [x] 5.2 Implementar endpoints `POST /quick-actions/clean`, `/auto-label`, `/organize`, `/custom`
    - Cada endpoint verifica autenticación, aplica `@limiter.limit("15/minute")`, delega a la función correspondiente de `quick_actions.py`, y retorna `{"status": "ok", "data": plan}`
    - Manejar `AI_UNAVAILABLE` (HTTP 503) y `RATE_LIMITED` (HTTP 429 con `retry_after`)
    - _Requisitos: 1.1, 2.1, 3.1, 4.3, 1.5, 6.1, 6.3, 6.5_

  - [x] 5.3 Implementar endpoint `POST /quick-actions/execute`
    - Recibe plan serializado y lista de `excluded_ids`, delega a `execute_plan`, retorna resultado
    - Verificar autenticación, aplicar rate limiting
    - _Requisitos: 1.3, 2.3, 3.3, 3.6, 6.5_

- [x] 6. Checkpoint — Verificar endpoints backend
  - Ejecutar tests de integración de los endpoints de quick actions, asegurar que pasan. Preguntar al usuario si surgen dudas.

- [x] 7. Añadir funciones API en el frontend `frontend/src/api.js`
  - Añadir funciones `quickActionClean()`, `quickActionAutoLabel()`, `quickActionOrganize()`, `quickActionCustom(prompt, actionType)`, `quickActionExecute(plan, excludedIds)` que llaman a los endpoints correspondientes
  - _Requisitos: 1.1, 2.1, 3.1, 4.3_

- [x] 8. Crear componente `ActionPreviewDialog.jsx`
  - [x] 8.1 Implementar diálogo de vista previa
    - Crear `frontend/src/components/ActionPreviewDialog.jsx` con props `{open, title, plan, onConfirm, onCancel, loading}`
    - Mostrar correos agrupados por acción (archivar, eliminar, etiquetar, mantener)
    - Checkbox por correo para excluir del plan
    - Resumen con contadores (total, archivar, eliminar, etiquetar)
    - Indicador de progreso durante ejecución
    - Usar `ConfirmDialog` existente cuando el plan incluye eliminaciones
    - _Requisitos: 1.2, 1.6, 2.2, 3.2, 3.4, 3.5, 3.6, 6.4_

  - [x] 8.2 Añadir estilos del diálogo en `frontend/src/styles.css`
    - Estilos para `.action-preview-dialog`, grupos de acciones, checkboxes de exclusión, resumen de contadores
    - Usar variables CSS existentes (`--surface`, `--primary`, `--border`, etc.)
    - _Requisitos: 3.2, 3.4_

- [x] 9. Crear componente `QuickActionsBar.jsx`
  - [x] 9.1 Implementar barra de acciones rápidas
    - Crear `frontend/src/components/QuickActionsBar.jsx` con props `{onActionComplete, addToast}`
    - Renderizar botones predefinidos (🧹 Limpiar, 🏷️ Auto-etiquetar, 📂 Organizar) y acciones personalizadas del usuario
    - Estado de carga independiente por botón (spinner en el botón activo, demás habilitados)
    - Botón "+" para abrir formulario de creación de acciones personalizadas
    - Tooltips en cada botón con descripción de la acción
    - Flujo completo: click → llamar API → mostrar ActionPreviewDialog → confirmar → ejecutar → toast con resultado → refrescar lista
    - _Requisitos: 5.1, 5.2, 5.3, 5.4, 5.5, 1.1, 1.4_

  - [x] 9.2 Implementar formulario de creación de acciones personalizadas
    - Campos: nombre, icono (emoji), prompt de IA, tipo de acción (select)
    - Validación: nombre no vacío, prompt ≥ 10 caracteres, actionType válido
    - Persistir en localStorage bajo clave `"quick_actions_custom"`
    - Botón de eliminar acción personalizada
    - _Requisitos: 4.1, 4.2, 4.4, 4.5_

  - [x] 9.3 Test de propiedad: validación de acciones personalizadas (P5)
    - **Propiedad 5: Validación de acciones personalizadas**
    - Generar strings aleatorios para name, prompt, actionType con fast-check
    - Verificar que la validación acepta si y solo si: nombre no vacío (trim), prompt ≥ 10 chars, actionType en `["label", "archive", "delete", "classify"]`
    - **Valida: Requisito 4.2**

  - [x] 9.4 Test de propiedad: persistencia round-trip en localStorage (P6)
    - **Propiedad 6: Persistencia round-trip de acciones personalizadas en localStorage**
    - Generar acciones personalizadas válidas aleatorias con fast-check
    - Guardar en localStorage y leer, verificar equivalencia de campos
    - **Valida: Requisitos 4.2, 4.4**

  - [x] 9.5 Test de propiedad: eliminación de acciones personalizadas (P7)
    - **Propiedad 7: Eliminación de acciones personalizadas**
    - Generar listas aleatorias de acciones + ID aleatorio de la lista
    - Eliminar y verificar que el ID no existe y los demás permanecen intactos
    - **Valida: Requisito 4.5**

  - [x] 9.6 Test de propiedad: estado de carga independiente por botón (P9)
    - **Propiedad 9: Estado de carga independiente por botón**
    - Generar conjuntos aleatorios de acciones con exactamente una en loading
    - Verificar que solo ese botón está deshabilitado y los demás habilitados
    - **Valida: Requisitos 5.2, 5.3**

  - [x] 9.7 Añadir estilos de la barra en `frontend/src/styles.css`
    - Estilos para `.quick-actions-bar`, botones de acción, spinner de carga, formulario de creación, tooltips
    - Usar variables CSS existentes del sistema de diseño
    - _Requisitos: 5.1, 5.5_

- [x] 10. Integrar componentes en `GmailPanel.jsx`
  - Importar `QuickActionsBar` y renderizarlo entre el toolbar existente y los filtros de categoría
  - Pasar `onActionComplete` (para refrescar la lista de correos) y `addToast` como props
  - _Requisitos: 5.1_

- [x] 11. Checkpoint final — Verificar integración completa
  - Ejecutar todos los tests backend y frontend, asegurar que pasan. Preguntar al usuario si surgen dudas.

## Notas

- Las tareas marcadas con `*` son opcionales y pueden omitirse para un MVP más rápido
- Cada tarea referencia los requisitos específicos para trazabilidad
- Los checkpoints aseguran validación incremental
- Los tests de propiedades validan las 10 propiedades de corrección del diseño
- Los tests unitarios validan ejemplos específicos y edge cases
