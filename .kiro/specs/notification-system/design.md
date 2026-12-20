# Documento de Diseño — Notification System

## Resumen de Investigación

- **`frontend/src/components/Toast.jsx`**: Sistema de toasts actual con `{id, message, type}`, auto-dismiss en 4s. Se mantiene para alertas rápidas.
- **`frontend/src/App.jsx`**: `addToast(message, type)` callback usado en todos los paneles. Se extenderá para crear notificaciones persistentes.
- **`app/cache.py`**: SQLite existente. Las notificaciones se almacenan en localStorage (frontend-only).

## Panorama General

Se añade un centro de notificaciones persistente al header de la app. Cada toast que se crea también genera una notificación persistente. El centro de notificaciones es un panel desplegable con historial, filtros por tipo, y gestión de estado leída/no leída. Es 100% frontend (localStorage), sin cambios en el backend.

```mermaid
graph TD
    A[Acción en la app] -->|addToast| B[Toast efímero - 4s]
    A -->|addNotification| C[Notificación persistente]
    C --> D[localStorage - max 100]
    D --> E[Centro de Notificaciones]
    E --> F[Badge contador no leídas]
    E --> G[Lista filtrable por tipo]
    E --> H[Marcar como leída]
```

## Arquitectura

### Frontend (2 archivos nuevos, 2 modificados)

1. **`NotificationCenter.jsx`** (nuevo) — Panel desplegable con historial de notificaciones.
2. **`NotificationBadge.jsx`** (nuevo) — Icono de campana con badge contador.
3. **`App.jsx`** (modificado) — Integra NotificationBadge en header, extiende addToast para crear notificaciones.
4. **`styles.css`** (modificado) — Estilos del centro de notificaciones.

### Sin cambios en backend — todo es frontend con localStorage.

## Componentes e Interfaces

### 1. NotificationCenter (`frontend/src/components/NotificationCenter.jsx`)

```jsx
// Props
{
  notifications: Notification[],
  onMarkRead: (id) => void,
  onMarkAllRead: () => void,
  onClear: () => void,
}

// Notification type
{
  id: string,          // UUID
  type: "info" | "success" | "error" | "warning",
  message: string,
  timestamp: string,   // ISO
  read: boolean,
  actionLabel?: string,  // "Ver detalles"
  actionData?: object,   // datos para la acción
}
```

### 2. NotificationBadge (`frontend/src/components/NotificationBadge.jsx`)

```jsx
// Props
{
  count: number,       // no leídas
  onClick: () => void, // toggle centro
}
```

### 3. Hooks de notificación en App.jsx

```jsx
const addNotification = useCallback((message, type, actionLabel, actionData) => {
  const notification = { id: crypto.randomUUID(), type, message,
    timestamp: new Date().toISOString(), read: false, actionLabel, actionData }
  setNotifications(prev => {
    const updated = [notification, ...prev].slice(0, 100) // FIFO max 100
    localStorage.setItem('notifications', JSON.stringify(updated))
    return updated
  })
}, [])
```

## Modelos de Datos

### Notificación (localStorage)

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `id` | string | UUID generado en cliente |
| `type` | string | info, success, error, warning |
| `message` | string | Texto de la notificación |
| `timestamp` | string | ISO timestamp |
| `read` | boolean | Estado leída/no leída |
| `actionLabel` | string? | Texto del botón de acción |
| `actionData` | object? | Datos asociados a la acción |

## Propiedades de Corrección

### Propiedad 1: Máximo 100 notificaciones
*Para cualquier* secuencia de notificaciones añadidas, el array nunca excede 100 elementos.

### Propiedad 2: FIFO — las más recientes primero
*Para cualquier* secuencia de notificaciones, el array está ordenado por timestamp descendente.

### Propiedad 3: Badge refleja no leídas
*Para cualquier* estado del array de notificaciones, el badge muestra exactamente el conteo de `read === false`.

### Propiedad 4: Marcar como leída es idempotente
*Para cualquier* notificación ya leída, marcarla como leída de nuevo no cambia el estado del array.

### Propiedad 5: Filtro por tipo es correcto
*Para cualquier* tipo seleccionado y array de notificaciones, el filtro retorna exactamente las notificaciones de ese tipo.

## Manejo de Errores

| Situación | Comportamiento |
|-----------|---------------|
| localStorage lleno | Eliminar las 20 más antiguas y reintentar |
| JSON corrupto en localStorage | Resetear a array vacío |
| Notificación sin tipo | Usar "info" por defecto |

## Estrategia de Testing

### Tests de Propiedades (fast-check)
- P1: Máximo 100 (100 iteraciones)
- P2: Orden FIFO (100 iteraciones)
- P3: Badge = count(!read) (100 iteraciones)
- P4: Idempotencia de marcar leída (100 iteraciones)
- P5: Filtro por tipo (100 iteraciones)

### Tests Unitarios
- Renderizar centro vacío
- Marcar todas como leídas
- Persistencia round-trip localStorage
- Badge muestra 0 cuando todas leídas
