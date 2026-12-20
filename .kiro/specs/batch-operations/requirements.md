# Documento de Requisitos — Batch Operations

## Introducción

Actualmente la app permite acciones individuales sobre correos y archivos (archivar un correo, eliminar un archivo). Esta funcionalidad añade selección múltiple con checkboxes, una barra de acciones masivas, y operaciones en lote para Gmail y Drive, permitiendo al usuario gestionar muchos items a la vez de forma eficiente.

## Glosario

- **Selector_Múltiple**: Sistema de checkboxes que permite seleccionar varios items en las listas de correos y archivos.
- **Barra_Acciones_Masivas**: Toolbar contextual que aparece cuando hay items seleccionados, mostrando las acciones disponibles.
- **Operación_Lote**: Acción que se ejecuta sobre múltiples items seleccionados simultáneamente.
- **Progreso_Lote**: Indicador visual del progreso de una operación en lote.

## Requisitos

### Requisito 1: Selección múltiple en Gmail

**User Story:** Como usuario, quiero poder seleccionar varios correos a la vez, para poder aplicar acciones masivas.

#### Criterios de Aceptación

1. EACH correo en la lista SHALL tener un checkbox a la izquierda para selección individual.
2. THE lista de correos SHALL incluir un checkbox "Seleccionar todos" en el header que selecciona/deselecciona todos los correos visibles.
3. WHEN el usuario hace clic en un correo con Shift presionado, THE sistema SHALL seleccionar el rango de correos entre el último seleccionado y el actual.
4. THE sistema SHALL mostrar un contador "X seleccionados" cuando hay correos seleccionados.

### Requisito 2: Barra de acciones masivas para Gmail

**User Story:** Como usuario, quiero ver las acciones disponibles cuando tengo correos seleccionados, para poder actuar sobre todos a la vez.

#### Criterios de Aceptación

1. WHEN hay al menos 1 correo seleccionado, THE Barra_Acciones_Masivas SHALL aparecer sobre la lista de correos con las acciones: "Archivar", "Eliminar", "Etiquetar", "Marcar como leído", "Clasificar con IA".
2. WHEN el usuario ejecuta una acción masiva destructiva (eliminar), THE sistema SHALL mostrar ConfirmDialog con el número de items afectados.
3. WHEN el usuario ejecuta una acción masiva, THE sistema SHALL mostrar Progreso_Lote con el número de items procesados sobre el total.
4. WHEN la operación termina, THE sistema SHALL mostrar un toast con el resumen (X archivados, Y fallidos).
5. WHEN el usuario deselecciona todos los correos, THE Barra_Acciones_Masivas SHALL desaparecer.

### Requisito 3: Selección múltiple en Drive

**User Story:** Como usuario, quiero poder seleccionar varios archivos a la vez en Drive.

#### Criterios de Aceptación

1. EACH archivo en la lista/tarjetas SHALL tener un checkbox para selección individual.
2. THE lista de archivos SHALL incluir un checkbox "Seleccionar todos" en el header.
3. WHEN hay archivos seleccionados, THE sistema SHALL mostrar un contador "X seleccionados".

### Requisito 4: Barra de acciones masivas para Drive

**User Story:** Como usuario, quiero poder ejecutar acciones masivas sobre archivos seleccionados en Drive.

#### Criterios de Aceptación

1. WHEN hay al menos 1 archivo seleccionado, THE Barra_Acciones_Masivas SHALL aparecer con las acciones: "Eliminar", "Mover a carpeta", "Organizar con IA".
2. WHEN el usuario ejecuta "Eliminar" masivo, THE sistema SHALL mostrar ConfirmDialog con la lista de archivos a eliminar.
3. WHEN el usuario ejecuta "Mover a carpeta", THE sistema SHALL mostrar un selector de carpeta destino.
4. THE sistema SHALL procesar las operaciones en lote secuencialmente y mostrar Progreso_Lote.

### Requisito 5: Gestión de errores en operaciones masivas

**User Story:** Como usuario, quiero saber qué pasó con cada item cuando una operación masiva falla parcialmente.

#### Criterios de Aceptación

1. IF una Operación_Lote falla parcialmente, THE sistema SHALL mostrar un resumen con: items exitosos, items fallidos, y motivo del fallo por item.
2. THE sistema SHALL continuar procesando los items restantes aunque uno falle (no abortar toda la operación).
3. WHEN una operación masiva se completa con errores, THE sistema SHALL ofrecer un botón "Reintentar fallidos" para volver a procesar solo los items que fallaron.
