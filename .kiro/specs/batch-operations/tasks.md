# Plan de Implementación: Batch Operations

## Resumen

Implementar selección múltiple y operaciones en lote para Gmail y Drive con barra de acciones masivas, progreso, y gestión de errores parciales.

## Tareas

- [ ] 1. Crear módulo `app/batch_service.py`
  - [ ] 1.1 Implementar `batch_gmail_action(credentials, action, message_ids, label)`
    - Procesar secuencialmente: archive, delete, label, mark_read
    - Resultado parcial: succeeded, failed, details por item
    - _Requisitos: 2.1, 5.1, 5.2_

  - [ ] 1.2 Implementar `batch_drive_action(credentials, action, file_ids, folder_id)`
    - Procesar: delete, move
    - Resultado parcial con detalles
    - _Requisitos: 4.1, 4.4, 5.1, 5.2_

  - [ ]* 1.3 Test de propiedad: contadores consistentes (P3)
    - succeeded + failed == total, len(details) == total
    - **Valida: Requisitos 2.3, 5.1**

  - [ ]* 1.4 Test de propiedad: confirmación para destructivas (P4)
    - delete con confirmed=false retorna requires_confirmation
    - **Valida: Requisito 2.2**

  - [ ]* 1.5 Test de propiedad: no aborta en fallo parcial (P5)
    - Resultado contiene tanto éxitos como fallos
    - **Valida: Requisito 5.2**

- [ ] 2. Crear endpoints batch en `app/main.py`
  - POST /batch/gmail (action, message_ids, label, confirmed)
  - POST /batch/drive (action, file_ids, folder_id, confirmed)
  - Autenticación, rate limiting, confirmación para destructivas
  - _Requisitos: 2.1, 2.2, 4.1, 4.2_

- [ ] 3. Checkpoint — Verificar backend batch

- [ ] 4. Crear componente `BatchActionsBar.jsx`
  - Barra contextual con acciones por tipo (gmail/drive)
  - Contador de seleccionados, botón deseleccionar
  - Progreso durante ejecución
  - Resultado con resumen + "Reintentar fallidos"
  - _Requisitos: 2.1, 2.3, 2.4, 2.5, 4.1, 5.1, 5.3_

- [ ] 5. Añadir selección múltiple en `GmailPanel.jsx`
  - [ ] 5.1 Checkboxes individuales y "Seleccionar todos"
    - _Requisitos: 1.1, 1.2_

  - [ ] 5.2 Selección de rango con Shift+click
    - _Requisitos: 1.3_

  - [ ] 5.3 Integrar BatchActionsBar
    - Aparece cuando hay seleccionados, desaparece al deseleccionar
    - _Requisitos: 1.4, 2.1, 2.5_

  - [ ]* 5.4 Test de propiedad: rango incluye extremos (P1)
    - **Valida: Requisito 1.3**

  - [ ]* 5.5 Test de propiedad: toggle selectAll idempotente (P2)
    - **Valida: Requisito 1.2**

- [ ] 6. Añadir selección múltiple en `DrivePanel.jsx`
  - Checkboxes, seleccionar todos, integrar BatchActionsBar
  - _Requisitos: 3.1, 3.2, 3.3, 4.1_

- [ ] 7. Añadir funciones API en `frontend/src/api.js`
  - `batchGmail(action, messageIds, label, confirmed)`
  - `batchDrive(action, fileIds, folderId, confirmed)`

- [ ] 8. Añadir estilos en `styles.css`
  - Checkboxes, barra masiva, progreso, resultado

- [ ] 9. Checkpoint final — Verificar integración completa

## Notas

- Tareas con `*` son opcionales para MVP
- Las operaciones batch procesan secuencialmente para respetar rate limits
- ConfirmDialog existente se reutiliza para confirmaciones
