# Documento de Requisitos — Notification System

## Introducción

La app actualmente usa toasts efímeros (desaparecen en 4 segundos) para notificar al usuario. Esta funcionalidad implementa un sistema de notificaciones más completo con un centro de notificaciones persistente, notificaciones por tipo (info, éxito, error, advertencia), historial consultable, y notificaciones de tareas de IA en segundo plano.

## Glosario

- **Centro_Notificaciones**: Panel desplegable que muestra el historial de notificaciones.
- **Notificación**: Mensaje persistente con tipo, timestamp, contenido y estado (leída/no leída).
- **Badge_Contador**: Indicador numérico sobre el icono de notificaciones que muestra las no leídas.
- **Toast**: Notificación efímera actual que desaparece automáticamente (se mantiene para alertas rápidas).

## Requisitos

### Requisito 1: Centro de notificaciones

**User Story:** Como usuario, quiero un centro de notificaciones donde pueda ver el historial de todas las alertas y resultados, para no perderme información importante.

#### Criterios de Aceptación

1. THE header SHALL mostrar un icono de campana con un Badge_Contador de notificaciones no leídas.
2. WHEN el usuario hace clic en la campana, THE Centro_Notificaciones SHALL abrirse como un panel desplegable mostrando las últimas 50 notificaciones ordenadas por fecha.
3. EACH Notificación SHALL mostrar: icono por tipo (ℹ️ info, ✅ éxito, ❌ error, ⚠️ advertencia), mensaje, timestamp relativo ("hace 5 min"), y estado visual (leída/no leída).
4. WHEN el usuario hace clic en una notificación, THE Centro_Notificaciones SHALL marcarla como leída.
5. THE Centro_Notificaciones SHALL incluir un botón "Marcar todas como leídas".

### Requisito 2: Notificaciones de tareas de IA

**User Story:** Como usuario, quiero recibir notificaciones cuando una tarea de IA termina, para saber cuándo puedo revisar los resultados.

#### Criterios de Aceptación

1. WHEN una acción de IA (clasificar, organizar, limpiar) se completa, THE sistema SHALL crear una Notificación con el resumen del resultado.
2. WHEN una acción de IA falla, THE sistema SHALL crear una Notificación de tipo error con el motivo del fallo.
3. THE Notificación de IA SHALL incluir un enlace/botón para ver los detalles del resultado.

### Requisito 3: Persistencia de notificaciones

**User Story:** Como usuario, quiero que mis notificaciones persistan entre sesiones, para poder revisar el historial después de cerrar y abrir la app.

#### Criterios de Aceptación

1. THE sistema SHALL almacenar las notificaciones en localStorage con un máximo de 100 entradas.
2. WHEN se alcanza el límite de 100, THE sistema SHALL eliminar las notificaciones más antiguas (FIFO).
3. THE sistema SHALL persistir el estado leída/no leída de cada notificación.

### Requisito 4: Filtros de notificaciones

**User Story:** Como usuario, quiero filtrar mis notificaciones por tipo, para encontrar rápidamente las que me interesan.

#### Criterios de Aceptación

1. THE Centro_Notificaciones SHALL incluir filtros por tipo: "Todas", "Info", "Éxito", "Error", "Advertencia".
2. WHEN el usuario selecciona un filtro, THE Centro_Notificaciones SHALL mostrar solo las notificaciones de ese tipo.
3. THE Badge_Contador SHALL reflejar siempre el total de no leídas (sin importar el filtro activo).
