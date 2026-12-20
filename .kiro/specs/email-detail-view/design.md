# Documento de Diseño — Vista de Detalle de Correo Electrónico

## Visión General

Este diseño implementa un panel lateral deslizante (`EmailDetailPanel`) que muestra el contenido completo de un correo electrónico seleccionado desde la lista existente en `GmailPanel`. El panel se abre desde la derecha con animación CSS, soporta navegación por teclado, acciones rápidas (archivar, eliminar, etiquetar, clasificar con IA), y se adapta a pantallas móviles (≤768px) ocupando el 100% del ancho.

El cambio principal en backend es extender `get_email_content` en `gmail_service.py` para extraer también el cuerpo HTML (`text/html`) además del texto plano actual. En frontend, se crea un nuevo componente `EmailDetailPanel.jsx` y se integra la librería DOMPurify para sanitizar HTML antes de renderizarlo.

## Arquitectura

```mermaid
graph TD
    subgraph Frontend
        GP[GmailPanel.jsx] -->|selectedEmailId| EDP[EmailDetailPanel.jsx]
        GP -->|filteredEmails| EDP
        EDP -->|api.getEmail| API[api.js]
        EDP -->|api.classifyEmail| API
        EDP -->|api.runEmailAgent| API
        EDP -->|HTML body| DP[DOMPurify]
        DP -->|sanitized HTML| EDP
    end

    subgraph Backend
        API -->|GET /gmail/email/:id| MAIN[main.py]
        MAIN --> GS[gmail_service.py]
        GS -->|text/plain + text/html| MAIN
    end
```

### Flujo de datos

1. El usuario hace clic en una fila de `email-list` dentro de `GmailPanel`
2. `GmailPanel` establece `selectedEmailId` en su estado
3. `EmailDetailPanel` se renderiza condicionalmente cuando `selectedEmailId !== null`
4. `EmailDetailPanel` llama a `api.getEmail(selectedEmailId)` via `useEffect`
5. El backend retorna `{ id, from, subject, date, body, body_html, labels }`
6. Si `body_html` existe, se sanitiza con DOMPurify y se renderiza con `dangerouslySetInnerHTML`
7. Si solo hay `body` (texto plano), se muestra en un `<pre>` con `white-space: pre-wrap`
8. Las acciones (archivar, eliminar, clasificar) usan los endpoints existentes en `api.js`

## Componentes e Interfaces

### 1. `EmailDetailPanel.jsx` (nuevo componente)

```jsx
// Props
{
  emailId: string | null,       // ID del correo seleccionado
  emails: Array,                // Lista filtrada de correos (para navegación ↑↓)
  classifications: Object,      // Mapa {emailId: classification} de caché local
  onClose: () => void,          // Callback para cerrar el panel
  onNavigate: (emailId) => void, // Callback para cambiar correo activo
  onEmailAction: () => void,    // Callback para refrescar lista tras acción
  addToast: (msg, type) => void // Callback para notificaciones
}
```

**Estado interno:**
- `emailData`: objeto completo del correo (de la API)
- `loading`: booleano, indica carga en curso
- `error`: string | null, mensaje de error
- `actionLoading`: objeto `{ archive: bool, delete: bool, classify: bool }` para deshabilitar botones

**Hooks:**
- `useEffect` para fetch al cambiar `emailId`
- `useEffect` para registrar listeners de teclado (Escape, ArrowUp, ArrowDown)

### 2. Modificaciones a `GmailPanel.jsx`

- Nuevo estado: `selectedEmailId` (string | null)
- Agregar `onClick` a cada `email-row` que establece `selectedEmailId`
- Renderizar `<EmailDetailPanel>` condicionalmente
- Ajustar grid CSS: cuando el panel está abierto, el layout cambia a `200px 1fr 420px`

### 3. Modificaciones a `gmail_service.py` (backend)

Extender `get_email_content` para buscar también partes `text/html`:

```python
def get_email_content(credentials: Credentials, msg_id: str) -> dict:
    """Obtiene el contenido completo de un correo, incluyendo HTML."""
    # ... código existente ...
    body = ""
    body_html = ""
    if "parts" in payload:
        for part in payload["parts"]:
            mime = part["mimeType"]
            data = part.get("body", {}).get("data", "")
            if mime == "text/plain" and data and not body:
                body = base64.urlsafe_b64decode(data).decode("utf-8")
            elif mime == "text/html" and data and not body_html:
                body_html = base64.urlsafe_b64decode(data).decode("utf-8")
    # ...
    return {
        "id": msg_id,
        "from": headers.get("From", ""),
        "to": headers.get("To", ""),
        "subject": headers.get("Subject", ""),
        "date": headers.get("Date", ""),
        "body": body,
        "body_html": body_html,
        "labels": msg.get("labelIds", []),
    }
```

### 4. Sanitización HTML con DOMPurify

Se usará la librería `dompurify` (npm) para sanitizar el HTML del correo antes de renderizarlo. Configuración:

```javascript
import DOMPurify from 'dompurify'

const sanitized = DOMPurify.sanitize(bodyHtml, {
  ALLOWED_TAGS: ['p', 'br', 'b', 'i', 'u', 'a', 'img', 'div', 'span',
                  'table', 'tr', 'td', 'th', 'thead', 'tbody', 'ul', 'ol',
                  'li', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'blockquote',
                  'pre', 'code', 'strong', 'em', 'hr'],
  ALLOWED_ATTR: ['href', 'src', 'alt', 'style', 'class', 'target', 'width', 'height'],
  ALLOW_DATA_ATTR: false,
  ADD_ATTR: ['target'],
  FORBID_TAGS: ['script', 'iframe', 'object', 'embed', 'form', 'input'],
})
```

Todos los enlaces se abren en `target="_blank"` con `rel="noopener noreferrer"`.


### 5. Navegación por teclado

Los event listeners se registran en un `useEffect` dentro de `EmailDetailPanel`:

- **Escape**: llama a `onClose()`
- **ArrowUp**: busca el índice actual en `emails`, si `index > 0` llama a `onNavigate(emails[index - 1].id)`
- **ArrowDown**: busca el índice actual en `emails`, si `index < emails.length - 1` llama a `onNavigate(emails[index + 1].id)`

Los listeners se agregan a `document` y se limpian en el cleanup del effect. Se usa `useCallback` para memoizar el handler.

### 6. Animación CSS

```css
.email-detail-panel {
  position: relative;
  width: 420px;
  background: var(--surface);
  border-left: 1px solid var(--border);
  animation: slideInRight 0.25s ease-out;
  overflow-y: auto;
  max-height: 70vh;
}

@keyframes slideInRight {
  from { transform: translateX(100%); opacity: 0; }
  to { transform: translateX(0); opacity: 1; }
}

@media (max-width: 768px) {
  .email-detail-panel {
    position: fixed;
    inset: 0;
    width: 100%;
    max-height: 100vh;
    z-index: 1500;
    border-radius: 0;
    animation: slideInRight 0.2s ease-out;
  }
}
```

## Modelos de Datos

### Respuesta de `GET /gmail/email/{msg_id}` (actualizada)

```json
{
  "status": "ok",
  "data": {
    "id": "msg_abc123",
    "from": "Juan Pérez <[email]>",
    "to": "María López <[email]>",
    "subject": "Reunión de proyecto",
    "date": "Mon, 15 Jan 2024 10:30:00 -0500",
    "body": "Texto plano del correo...",
    "body_html": "<div>HTML sanitizable del correo...</div>",
    "labels": ["INBOX", "UNREAD", "CATEGORY_PRIMARY"]
  }
}
```

### Estado interno de `EmailDetailPanel`

```typescript
// Representación conceptual (el proyecto usa JSX sin TypeScript)
interface EmailDetailState {
  emailData: {
    id: string
    from: string
    to: string
    subject: string
    date: string
    body: string
    body_html: string
    labels: string[]
  } | null
  loading: boolean
  error: string | null
  actionLoading: {
    archive: boolean
    delete: boolean
    classify: boolean
  }
}
```

### Clasificación (de caché existente)

```json
{
  "category": "principal",
  "action": "keep",
  "tags": ["destacado", "importante"],
  "labels": ["Proyecto-X"]
}
```


## Propiedades de Correctitud

*Una propiedad es una característica o comportamiento que debe mantenerse verdadero en todas las ejecuciones válidas de un sistema — esencialmente, una declaración formal sobre lo que el sistema debe hacer. Las propiedades sirven como puente entre especificaciones legibles por humanos y garantías de correctitud verificables por máquina.*

### Propiedad 1: Renderizado completo de cabeceras del correo

*Para cualquier* dato de correo electrónico con campos `from`, `to`, `date` y `subject` no vacíos, cuando el `EmailDetailPanel` renderiza ese correo, el DOM resultante debe contener los cuatro valores de cabecera visibles en la sección de cabeceras.

**Valida: Requisitos 1.1, 1.3, 2.1, 2.2, 2.3, 2.4, 3.1**

### Propiedad 2: Sanitización HTML elimina contenido peligroso

*Para cualquier* cadena HTML que contenga etiquetas `<script>`, `<iframe>`, `<object>`, `<embed>`, `<form>` o atributos `onclick`/`onerror`, después de aplicar la función de sanitización con DOMPurify, la salida no debe contener ninguna de esas etiquetas ni atributos de eventos JavaScript.

**Valida: Requisitos 3.2**

### Propiedad 3: Preservación de texto plano

*Para cualquier* cadena de texto plano no vacía usada como cuerpo del correo, cuando el `EmailDetailPanel` renderiza un correo sin `body_html` (solo `body`), el contenido textual del DOM debe contener la cadena original completa.

**Valida: Requisitos 3.3**

### Propiedad 4: Visualización de clasificación desde caché

*Para cualquier* correo con una clasificación existente en el mapa de clasificaciones (con campo `category` no vacío), cuando el `EmailDetailPanel` renderiza ese correo, el DOM debe contener un badge con el texto de la categoría correspondiente.

**Valida: Requisitos 5.1**

### Propiedad 5: Deshabilitación de botones durante acciones

*Para cualquier* tipo de acción (`archive`, `delete`, `classify`), cuando esa acción está en estado de carga (`actionLoading[tipo] === true`), el botón correspondiente en el `EmailDetailPanel` debe estar deshabilitado (`disabled === true`).

**Valida: Requisitos 6.6**

### Propiedad 6: Navegación por teclado con flechas

*Para cualquier* lista de correos con longitud ≥ 2 y cualquier índice válido del correo activo, presionar ArrowDown cuando el índice es menor que `length - 1` debe navegar al correo siguiente, presionar ArrowUp cuando el índice es mayor que 0 debe navegar al correo anterior, y en los límites (primer o último correo) la navegación debe mantener el correo activo sin cambios.

**Valida: Requisitos 7.2, 7.3, 7.4, 7.5**

### Propiedad 7: Extracción de cuerpo HTML en backend

*Para cualquier* mensaje de correo con partes MIME que incluyan tanto `text/plain` como `text/html`, la función `get_email_content` debe retornar ambos campos (`body` y `body_html`) con contenido no vacío, y el contenido decodificado debe coincidir con los datos originales codificados en base64.

**Valida: Requisitos 3.1, 3.2**


## Manejo de Errores

### Frontend

| Escenario | Comportamiento |
|---|---|
| `api.getEmail()` falla (red, 500, etc.) | Mostrar mensaje de error en el panel con botón "Reintentar" |
| `api.getEmail()` retorna 401 | Redirigir a `/auth/login` (comportamiento existente en `api.js`) |
| `api.getEmail()` retorna 429 | Mostrar toast "Límite de peticiones excedido" |
| Acción archivar/eliminar falla | Mostrar toast de error, re-habilitar botón |
| Clasificación IA falla (503) | Mostrar toast "IA no disponible", re-habilitar botón |
| `body` y `body_html` ambos vacíos | Mostrar mensaje "Este correo no tiene contenido textual" |
| DOMPurify no disponible | Fallback a mostrar solo texto plano |

### Backend

| Escenario | Comportamiento |
|---|---|
| Mensaje no encontrado (404) | `GmailServiceError` con hint descriptivo |
| Error de autenticación (401) | `GmailServiceError` con hint de re-autenticación |
| Cuota excedida (429) | `GmailServiceError` con hint de cuota |
| Parte MIME sin datos decodificables | Retornar campo vacío (`""`) sin lanzar excepción |
| Payload sin partes ni body | Retornar `body: ""` y `body_html: ""` |

## Estrategia de Testing

### Tests unitarios (ejemplos y edge cases)

Tests específicos para verificar comportamientos concretos:

- **Frontend (Vitest + @testing-library/react):**
  - El panel muestra spinner durante la carga (4.1)
  - El panel muestra contenido tras carga exitosa (4.2)
  - El panel muestra error y botón reintentar tras fallo (4.3)
  - El botón de cierre existe y llama a `onClose` (1.4, 1.5)
  - Botones de acciones existen: archivar, eliminar, etiquetar, clasificar (6.1)
  - Clic en archivar llama a la API y muestra toast (6.2)
  - Clic en eliminar muestra confirmación (6.3, 6.4)
  - Clic en clasificar IA llama al endpoint y actualiza badges (6.5)
  - Escape cierra el panel (7.1)
  - Correo sin body ni body_html muestra mensaje vacío (3.4)
  - Sin clasificación en caché, no muestra badge (5.2)

- **Backend (pytest):**
  - `get_email_content` retorna `body_html` vacío cuando no hay parte HTML
  - `get_email_content` retorna `to` en las cabeceras
  - `get_email_content` maneja payload sin partes

### Tests de propiedades (property-based testing)

Cada propiedad de correctitud se implementa como un único test de propiedades con mínimo 100 iteraciones.

- **Frontend (Vitest + fast-check):** Propiedades 1-6
  - Librería: `fast-check` (ya instalada en el proyecto)
  - Formato de tag: `Feature: email-detail-view, Property N: [descripción]`
  - Cada test genera datos aleatorios de correo y verifica la propiedad

- **Backend (pytest + Hypothesis):** Propiedad 7
  - Librería: `hypothesis` (ya usada en el proyecto)
  - Formato de tag: `Feature: email-detail-view, Property 7: Extracción de cuerpo HTML`
  - Genera payloads MIME aleatorios con partes text/plain y text/html

### Configuración

- Mínimo 100 iteraciones por test de propiedad (`{ numRuns: 100 }` en fast-check, `@settings(max_examples=100)` en Hypothesis)
- Cada test de propiedad referencia su propiedad del documento de diseño con un comentario
- Los tests unitarios y de propiedades son complementarios: los unitarios cubren ejemplos concretos y edge cases, los de propiedades verifican invariantes universales
