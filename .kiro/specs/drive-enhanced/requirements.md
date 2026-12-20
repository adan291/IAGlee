# Documento de Requisitos — Drive Enhanced

## Introducción

El panel de Google Drive actual muestra una tabla básica de archivos con opciones limitadas (recargar, buscar duplicados, auto-organizar, eliminar). Esta funcionalidad mejora significativamente la experiencia de Drive añadiendo vista previa de archivos, búsqueda con filtros, gestión de permisos compartidos, y una interfaz más rica con iconos, metadatos y acciones contextuales.

## Glosario

- **Panel_Drive**: Componente React `DrivePanel.jsx` que muestra los archivos de Google Drive.
- **Servicio_Drive**: Módulo `drive_service.py` que interactúa con la API de Google Drive.
- **Vista_Previa**: Panel lateral que muestra el contenido de un archivo sin descargarlo.
- **Filtro_Avanzado**: Controles de búsqueda por tipo de archivo, fecha, tamaño y propietario.
- **Tarjeta_Archivo**: Representación visual de un archivo con icono, nombre, metadatos y acciones.

## Requisitos

### Requisito 1: Vista previa de archivos

**User Story:** Como usuario, quiero poder previsualizar archivos de Drive sin salir de la app, para poder revisar contenido rápidamente.

#### Criterios de Aceptación

1. WHEN el usuario hace clic en un archivo, THE Panel_Drive SHALL abrir un panel lateral derecho con la vista previa del archivo.
2. THE Vista_Previa SHALL soportar imágenes (jpg, png, gif, webp), PDFs (iframe de Google Drive), y documentos de Google (Docs, Sheets, Slides) usando sus URLs de preview.
3. WHEN el archivo no tiene vista previa disponible, THE Vista_Previa SHALL mostrar el icono del tipo de archivo, nombre, tamaño y un botón "Abrir en Drive".
4. WHEN el usuario pulsa Escape o el botón de cerrar, THE Vista_Previa SHALL cerrarse.

### Requisito 2: Búsqueda con filtros avanzados

**User Story:** Como usuario, quiero buscar archivos en Drive con filtros por tipo, fecha y tamaño, para encontrar archivos específicos rápidamente.

#### Criterios de Aceptación

1. THE Panel_Drive SHALL mostrar una barra de búsqueda con campo de texto y botones de filtro desplegables.
2. THE Filtro_Avanzado SHALL permitir filtrar por: tipo de archivo (documento, hoja de cálculo, presentación, imagen, PDF, carpeta), rango de fechas (modificado en últimos 7/30/90 días), y tamaño (mayor/menor que X MB).
3. WHEN el usuario aplica filtros, THE Panel_Drive SHALL enviar la query combinada al Servicio_Drive y mostrar solo los archivos que coincidan.
4. WHEN el usuario limpia los filtros, THE Panel_Drive SHALL volver a mostrar todos los archivos.

### Requisito 3: Vista de tarjetas

**User Story:** Como usuario, quiero poder alternar entre vista de tabla y vista de tarjetas para mis archivos, para tener una experiencia visual más rica.

#### Criterios de Aceptación

1. THE Panel_Drive SHALL incluir un toggle para alternar entre vista de tabla (actual) y vista de tarjetas.
2. THE Tarjeta_Archivo SHALL mostrar: icono/thumbnail del tipo, nombre (truncado), tamaño, fecha de modificación, y propietario.
3. WHEN el usuario cambia de vista, THE Panel_Drive SHALL mantener los mismos archivos y filtros activos.
4. THE Panel_Drive SHALL recordar la preferencia de vista del usuario en localStorage.

### Requisito 4: Información de compartición

**User Story:** Como usuario, quiero ver con quién están compartidos mis archivos, para poder gestionar los permisos de acceso.

#### Criterios de Aceptación

1. THE Tarjeta_Archivo SHALL mostrar un indicador visual cuando el archivo está compartido con otros usuarios.
2. WHEN el usuario hace clic en el indicador de compartición, THE Panel_Drive SHALL mostrar la lista de personas con acceso y su nivel de permiso (viewer, commenter, editor).
3. THE Servicio_Drive SHALL obtener la información de permisos usando la API de Google Drive al cargar los archivos.

### Requisito 5: Paginación de archivos

**User Story:** Como usuario, quiero navegar por mis archivos con paginación, para poder ver todos mis archivos sin cargar todo de golpe.

#### Criterios de Aceptación

1. THE Servicio_Drive SHALL retornar archivos paginados con `nextPageToken` y estimación de total.
2. THE Panel_Drive SHALL mostrar botones "Anterior" y "Siguiente" para navegar entre páginas.
3. WHEN el usuario cambia de página, THE Panel_Drive SHALL mantener los filtros activos.
