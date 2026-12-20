# Plan de Implementación: Vista de Detalle de Correo Electrónico

## Resumen

Implementar un panel lateral deslizante que muestra el contenido completo de un correo seleccionado desde la lista de Gmail. El plan sigue un enfoque incremental: primero el backend (extracción HTML), luego el componente frontend con sus estilos, después las acciones y navegación por teclado, y finalmente el diseño responsive.

## Tareas

- [x] 1. Extender el backend para extraer cuerpo HTML y cabecera To
  - [x] 1.1 Modificar `get_email_content` en `ai-workspace-manager/app/gmail_service.py`
    - Agregar extracción de la parte `text/html` del payload MIME además de `text/plain`
    - Agregar extracción de la cabecera `To` de los headers del mensaje
    - Retornar los campos `body_html` y `to` en el diccionario de respuesta
    - Manejar payloads sin partes HTML retornando `body_html: ""`
    - _Requisitos: 3.1, 3.2, 2.2_

  - [x] 1.2 Escribir test de propiedad para extracción de cuerpo HTML (Hypothesis)
    - **Propiedad 7: Extracción de cuerpo HTML en backend**
    - Crear `ai-workspace-manager/tests/test_email_detail.py`
    - Generar payloads MIME aleatorios con partes `text/plain` y `text/html` usando Hypothesis
    - Verificar que `get_email_content` retorna ambos campos (`body` y `body_html`) con contenido correcto
    - Mínimo 100 iteraciones (`@settings(max_examples=100)`)
    - **Valida: Requisitos 3.1, 3.2**

- [x] 2. Checkpoint — Verificar backend
  - Asegurar que todos los tests pasan, preguntar al usuario si surgen dudas.

- [x] 3. Crear componente EmailDetailPanel con cabeceras y cuerpo
  - [x] 3.1 Instalar DOMPurify en el frontend
    - Ejecutar `npm install dompurify` en `ai-workspace-manager/frontend`
    - _Requisitos: 3.2_

  - [x] 3.2 Crear `ai-workspace-manager/frontend/src/components/EmailDetailPanel.jsx`
    - Implementar componente con props: `emailId`, `emails`, `classifications`, `onClose`, `onNavigate`, `onEmailAction`, `addToast`
    - Estado interno: `emailData`, `loading`, `error`, `actionLoading`
    - `useEffect` para fetch de `api.getEmail(emailId)` al cambiar `emailId`
    - Renderizar sección de cabeceras: Subject como título, From, To, Date
    - Renderizar cuerpo HTML sanitizado con DOMPurify (configuración de tags permitidos del diseño) usando `dangerouslySetInnerHTML`
    - Renderizar texto plano en `<pre>` con `white-space: pre-wrap` cuando no hay `body_html`
    - Mostrar mensaje "Este correo no tiene contenido textual" cuando `body` y `body_html` están vacíos
    - Mostrar spinner durante la carga y mensaje de error con botón "Reintentar" si falla
    - Botón de cierre visible en la esquina superior del panel
    - _Requisitos: 1.1, 1.4, 1.5, 2.1, 2.2, 2.3, 2.4, 3.1, 3.2, 3.3, 3.4, 4.1, 4.2, 4.3_

  - [x] 3.3 Integrar EmailDetailPanel en `ai-workspace-manager/frontend/src/components/GmailPanel.jsx`
    - Agregar estado `selectedEmailId` (string | null)
    - Agregar `onClick` a cada `email-row` que establece `selectedEmailId`
    - Renderizar `<EmailDetailPanel>` condicionalmente cuando `selectedEmailId !== null`
    - Pasar `filteredEmails`, `classified`, `onClose`, `onNavigate`, `onEmailAction`, `addToast` como props
    - Ajustar grid CSS del layout: cuando el panel está abierto, cambiar a `200px 1fr 420px`
    - _Requisitos: 1.1, 1.2, 1.3_

  - [x] 3.4 Escribir test de propiedad para renderizado de cabeceras (fast-check)
    - **Propiedad 1: Renderizado completo de cabeceras del correo**
    - Generar datos de correo aleatorios con campos `from`, `to`, `date`, `subject` no vacíos
    - Verificar que el DOM contiene los cuatro valores visibles en la sección de cabeceras
    - Mínimo 100 iteraciones (`{ numRuns: 100 }`)
    - **Valida: Requisitos 1.1, 1.3, 2.1, 2.2, 2.3, 2.4, 3.1**

  - [x] 3.5 Escribir test de propiedad para sanitización HTML (fast-check)
    - **Propiedad 2: Sanitización HTML elimina contenido peligroso**
    - Generar cadenas HTML aleatorias con etiquetas `<script>`, `<iframe>`, `<object>`, `<embed>`, `<form>` y atributos `onclick`/`onerror`
    - Verificar que la salida sanitizada no contiene ninguna de esas etiquetas ni atributos de eventos
    - Mínimo 100 iteraciones (`{ numRuns: 100 }`)
    - **Valida: Requisitos 3.2**

  - [x] 3.6 Escribir test de propiedad para preservación de texto plano (fast-check)
    - **Propiedad 3: Preservación de texto plano**
    - Generar cadenas de texto plano no vacías como cuerpo del correo
    - Verificar que el DOM contiene la cadena original completa cuando no hay `body_html`
    - Mínimo 100 iteraciones (`{ numRuns: 100 }`)
    - **Valida: Requisitos 3.3**

- [x] 4. Checkpoint — Verificar panel básico
  - Asegurar que todos los tests pasan, preguntar al usuario si surgen dudas.

- [x] 5. Implementar clasificación, acciones y navegación por teclado
  - [x] 5.1 Agregar visualización de clasificación desde caché en `EmailDetailPanel.jsx`
    - Mostrar badge de categoría y etiquetas cuando el correo tiene clasificación en `classifications`
    - Mostrar área vacía sin badge cuando no hay clasificación
    - _Requisitos: 5.1, 5.2_

  - [x] 5.2 Implementar botones de acciones en `EmailDetailPanel.jsx`
    - Botón "Archivar": llama a `api.runEmailAgent('archive', { message_id })`, muestra toast de confirmación
    - Botón "Eliminar": muestra diálogo de confirmación antes de ejecutar, cierra panel y refresca lista tras confirmar
    - Botón "Clasificar con IA": llama a `api.classifyEmail(emailId)`, actualiza badges con resultado
    - Deshabilitar botón correspondiente y mostrar indicador de progreso mientras la acción está en ejecución
    - Usar `actionLoading` para controlar estado de cada botón
    - _Requisitos: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6_

  - [x] 5.3 Implementar navegación por teclado en `EmailDetailPanel.jsx`
    - `useEffect` para registrar listeners en `document` para Escape, ArrowUp, ArrowDown
    - Escape: llama a `onClose()`
    - ArrowUp: navega al correo anterior si `index > 0`, sin cambios si es el primero
    - ArrowDown: navega al correo siguiente si `index < length - 1`, sin cambios si es el último
    - Limpiar listeners en cleanup del effect
    - _Requisitos: 7.1, 7.2, 7.3, 7.4, 7.5_

  - [x] 5.4 Escribir test de propiedad para visualización de clasificación (fast-check)
    - **Propiedad 4: Visualización de clasificación desde caché**
    - Generar correos con clasificaciones aleatorias (campo `category` no vacío)
    - Verificar que el DOM contiene un badge con el texto de la categoría
    - Mínimo 100 iteraciones (`{ numRuns: 100 }`)
    - **Valida: Requisitos 5.1**

  - [x] 5.5 Escribir test de propiedad para deshabilitación de botones (fast-check)
    - **Propiedad 5: Deshabilitación de botones durante acciones**
    - Para cada tipo de acción (`archive`, `delete`, `classify`), cuando `actionLoading[tipo] === true`, verificar que el botón está deshabilitado
    - Mínimo 100 iteraciones (`{ numRuns: 100 }`)
    - **Valida: Requisitos 6.6**

  - [x] 5.6 Escribir test de propiedad para navegación por teclado (fast-check)
    - **Propiedad 6: Navegación por teclado con flechas**
    - Generar listas de correos con longitud ≥ 2 y un índice válido del correo activo
    - Verificar que ArrowDown navega al siguiente (si no es último), ArrowUp al anterior (si no es primero), y en los límites mantiene el correo activo
    - Mínimo 100 iteraciones (`{ numRuns: 100 }`)
    - **Valida: Requisitos 7.2, 7.3, 7.4, 7.5**

- [x] 6. Agregar estilos CSS y diseño responsive
  - [x] 6.1 Agregar estilos del panel de detalle en `ai-workspace-manager/frontend/src/styles.css`
    - Estilos para `.email-detail-panel`: ancho 420px, borde izquierdo, overflow-y auto, max-height 70vh
    - Animación `slideInRight` para apertura del panel
    - Estilos para cabeceras, cuerpo, botones de acciones, spinner, error, badges
    - Estilos para botón de cierre y botón "Volver" en móvil
    - _Requisitos: 1.1, 1.4, 1.5_

  - [x] 6.2 Implementar diseño responsive en `ai-workspace-manager/frontend/src/styles.css`
    - Media query `max-width: 768px`: panel ocupa 100% del ancho, posición fixed, z-index 1500
    - Mostrar botón "Volver" prominente en modo móvil
    - En pantallas grandes, el panel permite ver parcialmente la lista al lado izquierdo
    - _Requisitos: 8.1, 8.2, 8.3_

- [x] 7. Checkpoint final — Verificar integración completa
  - Asegurar que todos los tests pasan, preguntar al usuario si surgen dudas.

## Notas

- Las tareas marcadas con `*` son opcionales y pueden omitirse para un MVP más rápido
- Cada tarea referencia requisitos específicos para trazabilidad
- Los checkpoints aseguran validación incremental
- Los tests de propiedades validan invariantes universales de correctitud
- Los tests unitarios validan ejemplos concretos y edge cases
