# Documento de Requisitos — Keyboard Shortcuts

## Introducción

La app actualmente no tiene atajos de teclado definidos. Toda la interacción es por ratón. Esta funcionalidad añade atajos de teclado para las acciones más comunes (navegación entre pestañas, búsqueda, acciones sobre correos/archivos), un panel de ayuda con la lista de atajos, y mejoras de accesibilidad para navegación por teclado.

## Glosario

- **Gestor_Atajos**: Módulo JavaScript que registra y gestiona los atajos de teclado globales.
- **Panel_Ayuda**: Modal que muestra la lista completa de atajos de teclado disponibles.
- **Atajo**: Combinación de teclas que ejecuta una acción específica en la app.
- **Contexto**: Sección activa de la app que determina qué atajos están disponibles.

## Requisitos

### Requisito 1: Atajos de navegación global

**User Story:** Como usuario, quiero poder navegar entre las secciones de la app con el teclado, para ser más eficiente.

#### Criterios de Aceptación

1. THE Gestor_Atajos SHALL registrar los siguientes atajos globales:
   - `G + M`: Ir a Gmail
   - `G + D`: Ir a Drive
   - `G + A`: Ir a Agentes
   - `/` o `Ctrl+K`: Enfocar la barra de comandos
   - `?`: Abrir Panel_Ayuda
   - `Escape`: Cerrar modal/panel activo
2. THE Gestor_Atajos SHALL ignorar atajos cuando el foco está en un campo de texto (input, textarea).
3. WHEN el usuario ejecuta un atajo de navegación, THE app SHALL cambiar a la pestaña correspondiente inmediatamente.

### Requisito 2: Atajos en el panel de Gmail

**User Story:** Como usuario, quiero poder gestionar correos con atajos de teclado, como en Gmail web.

#### Criterios de Aceptación

1. THE Gestor_Atajos SHALL registrar atajos en contexto Gmail:
   - `J` / `K`: Siguiente / anterior correo en la lista
   - `O` o `Enter`: Abrir correo seleccionado
   - `E`: Archivar correo seleccionado
   - `#`: Eliminar correo seleccionado (con confirmación)
   - `L`: Etiquetar correo seleccionado
   - `R`: Refrescar lista de correos
   - `N` / `P`: Página siguiente / anterior
2. THE Panel_Gmail SHALL mostrar un indicador visual del correo actualmente seleccionado por teclado.
3. WHEN el usuario ejecuta una acción destructiva por atajo (#), THE sistema SHALL mostrar ConfirmDialog.

### Requisito 3: Atajos en el panel de Drive

**User Story:** Como usuario, quiero poder gestionar archivos con atajos de teclado.

#### Criterios de Aceptación

1. THE Gestor_Atajos SHALL registrar atajos en contexto Drive:
   - `J` / `K`: Siguiente / anterior archivo en la lista
   - `O` o `Enter`: Abrir/previsualizar archivo seleccionado
   - `#`: Eliminar archivo seleccionado (con confirmación)
   - `R`: Refrescar lista de archivos
   - `V`: Alternar vista tabla/tarjetas
2. THE Panel_Drive SHALL mostrar un indicador visual del archivo actualmente seleccionado.

### Requisito 4: Panel de ayuda de atajos

**User Story:** Como usuario, quiero ver una lista de todos los atajos disponibles, para poder aprenderlos.

#### Criterios de Aceptación

1. WHEN el usuario pulsa `?`, THE Panel_Ayuda SHALL abrirse como un modal centrado.
2. THE Panel_Ayuda SHALL organizar los atajos por contexto: "Global", "Gmail", "Drive", "Agentes".
3. EACH atajo en el Panel_Ayuda SHALL mostrar: combinación de teclas (estilizada como badges), y descripción de la acción.
4. WHEN el usuario pulsa Escape o hace clic fuera, THE Panel_Ayuda SHALL cerrarse.

### Requisito 5: Accesibilidad y focus management

**User Story:** Como usuario que usa tecnologías asistivas, quiero que la app sea navegable por teclado con indicadores de foco claros.

#### Criterios de Aceptación

1. ALL elementos interactivos (botones, links, inputs) SHALL tener un outline de foco visible cuando se navega con Tab.
2. THE app SHALL usar `aria-label` en botones que solo tienen icono/emoji.
3. THE app SHALL gestionar el foco correctamente al abrir/cerrar modales (focus trap).
4. THE app SHALL anunciar cambios de pestaña y acciones importantes usando `aria-live` regions.
