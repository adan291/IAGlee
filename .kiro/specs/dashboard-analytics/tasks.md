# Plan de Implementación: Dashboard Analytics

## Resumen

Transformar el dashboard de 4 tarjetas estáticas a un centro de analíticas con gráficos, métricas dinámicas, y resumen de actividad de IA.

## Tareas

- [ ] 1. Añadir tabla `ai_activity_log` en `app/cache.py`
  - CREATE TABLE con campos: id, action_type, items_processed, result, details, created_at
  - _Requisitos: 3.3_

- [ ] 2. Crear módulo `app/analytics_service.py`
  - [ ] 2.1 Implementar `get_summary(credentials)`
    - Calcular: unread_count, classified_today, organized_week, ai_actions_count
    - _Requisitos: 1.1, 1.2, 1.3_

  - [ ] 2.2 Implementar `get_email_distribution(credentials)`
    - Distribución por categoría desde clasificaciones en caché
    - _Requisitos: 4.1, 4.2_

  - [ ] 2.3 Implementar `get_ai_activity(limit)` y `log_ai_activity(...)`
    - CRUD sobre tabla ai_activity_log
    - _Requisitos: 3.1, 3.2, 3.3_

  - [ ] 2.4 Implementar `get_drive_usage(credentials)`
    - Cuota de Drive via API `about` endpoint
    - _Requisitos: 5.1, 5.2, 5.3_

  - [ ]* 2.5 Test de propiedad: métricas no negativas (P1)
    - **Valida: Requisito 1.1**

  - [ ]* 2.6 Test de propiedad: distribución suma 100% (P2)
    - **Valida: Requisito 4.1**

  - [ ]* 2.7 Test de propiedad: log FIFO (P3)
    - **Valida: Requisito 3.1**

- [ ] 3. Crear endpoints en `app/main.py`
  - GET /analytics/summary, /analytics/ai-activity, /analytics/drive-usage
  - Autenticación, rate limiting
  - _Requisitos: 1.1, 3.1, 5.1_

- [ ] 4. Checkpoint — Verificar backend analytics

- [ ] 5. Instalar dependencia `react-chartjs-2` + `chart.js`
  - `npm install react-chartjs-2 chart.js` en frontend/
  - _Requisitos: 2.1_

- [ ] 6. Crear componente `DashboardPanel.jsx`
  - [ ] 6.1 Tarjetas de métricas mejoradas
    - Valor actual, icono, tendencia (↑/↓)
    - _Requisitos: 1.1, 1.2_

  - [ ] 6.2 Gráfico de barras — actividad de correo por día
    - Chart.js Bar chart con colores por categoría, tooltips
    - _Requisitos: 2.1, 2.2, 2.3_

  - [ ] 6.3 Gráfico de dona — distribución por categoría
    - Chart.js Doughnut chart, click filtra Gmail
    - _Requisitos: 4.1, 4.2_

  - [ ] 6.4 Timeline de actividad IA
    - Lista de últimas 10 acciones con tipo, items, resultado, fecha
    - _Requisitos: 3.1, 3.2_

  - [ ] 6.5 Barra de progreso — espacio en Drive
    - Barra con usado/total, desglose por tipo
    - _Requisitos: 5.1, 5.2_

- [ ] 7. Añadir funciones API en `frontend/src/api.js`
  - `getAnalyticsSummary()`, `getAIActivity()`, `getDriveUsage()`

- [ ] 8. Integrar DashboardPanel en `App.jsx`
  - Reemplazar stat-cards actuales con DashboardPanel
  - _Requisitos: 1.1_

- [ ] 9. Añadir estilos en `styles.css`
  - Estilos para tarjetas mejoradas, contenedores de gráficos, timeline

- [ ] 10. Integrar `log_ai_activity` en endpoints existentes
  - Llamar a `log_ai_activity` en: auto_organize_gmail, classify, quick-actions
  - _Requisitos: 3.3_

- [ ] 11. Checkpoint final — Verificar integración completa

## Notas

- Tareas con `*` son opcionales para MVP
- react-chartjs-2 es ~60KB gzipped, ligero para el proyecto
- Los gráficos usan colores del tema CSS existente
