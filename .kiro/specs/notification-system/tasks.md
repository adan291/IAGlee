# Plan de Implementación: Notification System

## Resumen

Implementar centro de notificaciones persistente con historial, filtros por tipo, badge de no leídas, y persistencia en localStorage. 100% frontend.

## Tareas

- [ ] 1. Crear componente `NotificationBadge.jsx`
  - Icono de campana con badge numérico de no leídas
  - Props: count, onClick
  - _Requisitos: 1.1_

- [ ] 2. Crear componente `NotificationCenter.jsx`
  - [ ] 2.1 Implementar panel desplegable con lista de notificaciones
    - Ordenadas por fecha descendente, máximo 50 visibles
    - Icono por tipo (ℹ️, ✅, ❌, ⚠️), mensaje, timestamp relativo
    - Estado visual leída/no leída
    - _Requisitos: 1.2, 1.3_

  - [ ] 2.2 Implementar filtros por tipo
    - Chips: Todas, Info, Éxito, Error, Advertencia
    - _Requisitos: 4.1, 4.2_

  - [ ] 2.3 Implementar acciones: marcar como leída, marcar todas, limpiar
    - Click en notificación → marcar leída
    - Botón "Marcar todas como leídas"
    - _Requisitos: 1.4, 1.5_

  - [ ]* 2.4 Test de propiedad: máximo 100 notificaciones (P1)
    - **Valida: Requisito 3.1**

  - [ ]* 2.5 Test de propiedad: orden FIFO (P2)
    - **Valida: Requisito 3.1**

  - [ ]* 2.6 Test de propiedad: badge = count no leídas (P3)
    - **Valida: Requisito 1.1**

  - [ ]* 2.7 Test de propiedad: marcar leída idempotente (P4)
    - **Valida: Requisito 1.4**

  - [ ]* 2.8 Test de propiedad: filtro por tipo correcto (P5)
    - **Valida: Requisito 4.1**

- [ ] 3. Implementar hook `useNotifications` en App.jsx
  - Estado: notifications[], addNotification, markRead, markAllRead
  - Persistencia en localStorage (max 100, FIFO)
  - Extender addToast para crear notificación persistente
  - _Requisitos: 2.1, 2.2, 3.1, 3.2, 3.3_

- [ ] 4. Integrar en App.jsx
  - NotificationBadge en header
  - NotificationCenter como panel desplegable
  - Conectar addNotification con acciones de IA
  - _Requisitos: 1.1, 2.1, 2.3_

- [ ] 5. Añadir estilos en `styles.css`
  - Estilos para badge, panel desplegable, notificaciones, filtros

- [ ] 6. Checkpoint final — Verificar integración completa

## Notas

- Tareas con `*` son opcionales para MVP
- 100% frontend, sin cambios en backend
- Los toasts existentes se mantienen para alertas rápidas
