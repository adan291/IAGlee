# Documento de Diseño — Keyboard Shortcuts

## Resumen de Investigación

- **`frontend/src/App.jsx`**: Tabs con `setTab('gmail'|'drive'|'agents')`. Barra de comandos con input. Sin atajos de teclado.
- **`frontend/src/components/GmailPanel.jsx`**: Lista de correos sin selección por teclado. Sin focus management.
- **`frontend/src/components/DrivePanel.jsx`**: Tabla de archivos sin selección por teclado.
- **`frontend/src/components/ConfirmDialog.jsx`**: Modal sin focus trap.

## Panorama General

Se implementa un sistema de atajos de teclado con un gestor centralizado (custom hook `useKeyboardShortcuts`), atajos contextuales por panel, un modal de ayuda, y mejoras de accesibilidad (focus visible, aria-labels, focus trap en modales). Es 100% frontend, sin cambios en backend.

```mermaid
graph TD
    A[useKeyboardShortcuts hook] --> B[Atajos globales - G+M, G+D, /, ?]
    A --> C[Atajos Gmail - J, K, O, E, #]
    A --> D[Atajos Drive - J, K, O, #, V]
    B --> E[Cambiar tab / Enfocar búsqueda]
    C --> F[Navegar/actuar sobre correos]
    D --> G[Navegar/actuar sobre archivos]
    A --> H[ShortcutsHelpModal]
```

## Arquitectura

### Frontend (2 archivos nuevos, 5 modificados)

1. **`useKeyboardShortcuts.js`** (nuevo) — Custom hook para gestión de atajos.
2. **`ShortcutsHelpModal.jsx`** (nuevo) — Modal con lista de atajos.
3. **`App.jsx`** (modificado) — Registra atajos globales, integra modal de ayuda.
4. **`GmailPanel.jsx`** (modificado) — Selección por teclado, indicador visual.
5. **`DrivePanel.jsx`** (modificado) — Selección por teclado, indicador visual.
6. **`ConfirmDialog.jsx`** (modificado) — Focus trap.
7. **`styles.css`** (modificado) — Focus visible, indicadores de selección.

### Sin cambios en backend.

## Componentes e Interfaces

### 1. useKeyboardShortcuts (`frontend/src/hooks/useKeyboardShortcuts.js`)

```javascript
// Uso:
useKeyboardShortcuts({
  shortcuts: [
    { keys: ['g', 'm'], action: () => setTab('gmail'), context: 'global' },
    { keys: ['j'], action: () => selectNext(), context: 'gmail' },
    // ...
  ],
  activeContext: 'gmail',  // contexto activo actual
  enabled: true,           // desactivar cuando hay input enfocado
})

// Internamente:
// - Escucha keydown en document
// - Soporta secuencias de 2 teclas (g+m) con timeout de 500ms
// - Ignora cuando el foco está en input/textarea/select
// - Filtra por contexto activo + 'global'
```

### 2. ShortcutsHelpModal (`frontend/src/components/ShortcutsHelpModal.jsx`)

```jsx
// Props
{
  open: boolean,
  onClose: () => void,
}

// Muestra atajos agrupados por contexto:
// Global: G+M (Gmail), G+D (Drive), G+A (Agentes), / (Buscar), ? (Ayuda)
// Gmail: J/K (navegar), O (abrir), E (archivar), # (eliminar), R (refrescar)
// Drive: J/K (navegar), O (abrir), # (eliminar), R (refrescar), V (cambiar vista)
```

### 3. Focus management

```jsx
// En ConfirmDialog: focus trap con useEffect
useEffect(() => {
  if (open) {
    const firstButton = dialogRef.current?.querySelector('button')
    firstButton?.focus()
  }
}, [open])

// En GmailPanel/DrivePanel: selectedIndex state
const [selectedIndex, setSelectedIndex] = useState(-1)
// Clase CSS: className={`email-row ${i === selectedIndex ? 'keyboard-selected' : ''}`}
```

## Modelos de Datos

### Shortcut definition

```javascript
{
  keys: string[],        // ['g', 'm'] para secuencia, ['e'] para tecla simple
  action: () => void,
  context: string,       // 'global' | 'gmail' | 'drive' | 'agents'
  description: string,   // para el modal de ayuda
  requiresConfirm: boolean  // true para acciones destructivas
}
```

## Propiedades de Corrección

### Propiedad 1: Atajos no se disparan en inputs
*Para cualquier* atajo y cualquier evento keydown con target en input/textarea/select, la acción no debe ejecutarse.

### Propiedad 2: Solo atajos del contexto activo se ejecutan
*Para cualquier* atajo con contexto específico, solo se ejecuta si el contexto activo coincide o el atajo es global.

### Propiedad 3: Secuencias de 2 teclas requieren ambas
*Para cualquier* atajo de secuencia (ej: g+m), presionar solo la primera tecla no debe ejecutar la acción.

### Propiedad 4: selectedIndex siempre está en rango
*Para cualquier* lista de N items, selectedIndex está en [-1, N-1] donde -1 significa ninguno seleccionado.

## Manejo de Errores

| Situación | Comportamiento |
|-----------|---------------|
| Atajo en input | Ignorar, dejar que el input procese la tecla |
| Acción destructiva sin confirmación | Abrir ConfirmDialog |
| Lista vacía + J/K | No hacer nada |
| Modal abierto + atajo | Solo Escape funciona |

## Estrategia de Testing

### Tests de Propiedades (fast-check)
- P1: No disparo en inputs (100 iteraciones)
- P2: Filtro por contexto (100 iteraciones)
- P3: Secuencias completas (100 iteraciones)
- P4: selectedIndex en rango (100 iteraciones)

### Tests Unitarios
- useKeyboardShortcuts con distintos contextos
- ShortcutsHelpModal renderiza todos los atajos
- Focus trap en ConfirmDialog
- Navegación J/K en lista de correos
