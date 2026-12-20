# Plan de Implementación: Agent Improvements

## Resumen

Mejorar el panel de agentes con historial persistente, logs en tiempo real, configuración por agente, tarjetas mejoradas, y ejecución programada.

## Tareas

- [ ] 1. Añadir tabla `agent_executions` en `app/cache.py`
  - CREATE TABLE con: id, agent_name, task, started_at, duration_ms, result, items_processed, details, created_at
  - _Requisitos: 1.3_

- [ ] 2. Crear módulo `app/agent_history.py`
  - [ ] 2.1 Implementar `log_execution(agent_name, task, duration_ms, result, items_processed, details)`
    - Insertar en SQLite, retornar ID
    - _Requisitos: 1.2, 1.3_

  - [ ] 2.2 Implementar `get_history(limit)` y `get_execution_detail(id)`
    - Consultar SQLite, ordenar por started_at DESC
    - _Requisitos: 1.1, 1.4_

  - [ ] 2.3 Implementar `get_today_count(agent_name)`
    - Contar ejecuciones exitosas de hoy
    - _Requisitos: 4.3_

  - [ ]* 2.4 Test de propiedad: historial ordenado DESC (P1)
    - **Valida: Requisito 1.1**

  - [ ]* 2.5 Test de propiedad: conteo del día correcto (P2)
    - **Valida: Requisito 4.3**

- [ ] 3. Crear endpoints de historial en `app/main.py`
  - GET /agents/history, GET /agents/history/{id}
  - _Requisitos: 1.1, 1.4_

- [ ] 4. Integrar logging en endpoints de agentes existentes
  - Llamar `log_execution` en run_email_agent, run_drive_agent, run_command_agent
  - Medir duración con time.time()
  - _Requisitos: 1.2, 1.3_

- [ ] 5. Checkpoint — Verificar backend historial

- [ ] 6. Crear componente `AgentConfigModal.jsx`
  - Formulario de configuración por tipo de agente
  - EmailAgent: max_emails, auto_confirm, categorías
  - DriveAgent: max_files, tipos incluir/excluir
  - Persistir en localStorage
  - _Requisitos: 3.1, 3.2, 3.3, 3.4_

  - [ ]* 6.1 Test de propiedad: config persiste round-trip (P3)
    - **Valida: Requisito 3.4**

- [ ] 7. Actualizar `AgentsPanel.jsx`
  - [ ] 7.1 Tarjetas de agente mejoradas
    - Nombre, descripción, estado (idle/running/error), badge ejecuciones del día
    - Barra de progreso durante ejecución
    - _Requisitos: 4.1, 4.2, 4.3_

  - [ ] 7.2 Panel de logs en tiempo real
    - Mostrar steps del agente durante ejecución, auto-scroll
    - _Requisitos: 2.1, 2.2, 2.3, 2.4_

  - [ ] 7.3 Pestaña de historial
    - Lista de ejecuciones, click para ver detalle
    - _Requisitos: 1.1, 1.2, 1.4_

  - [ ] 7.4 Botón de configuración por agente
    - Abre AgentConfigModal, aplica config en ejecución
    - _Requisitos: 3.1_

- [ ] 8. Implementar ejecución programada
  - [ ] 8.1 Endpoints POST/DELETE/GET /agents/{name}/schedule
    - Usar APScheduler existente para programar tareas
    - _Requisitos: 5.1, 5.2_

  - [ ] 8.2 UI de programación en tarjeta de agente
    - Selector: cada hora, cada día, cada semana
    - Indicador visual de programación activa
    - _Requisitos: 5.3, 5.4_

- [ ] 9. Añadir funciones API en `frontend/src/api.js`
  - `getAgentHistory()`, `getExecutionDetail(id)`, `scheduleAgent(name, interval)`, `cancelSchedule(name)`

- [ ] 10. Añadir estilos en `styles.css`
  - Tarjetas mejoradas, logs, historial, config modal, programación

- [ ] 11. Checkpoint final — Verificar integración completa

## Notas

- Tareas con `*` son opcionales para MVP
- El historial usa SQLite existente (app/cache.py)
- APScheduler ya está configurado en main.py (startup_scheduler)
