# Documento de Requisitos — Vista de Detalle de Correo Electrónico

## Introducción

Esta funcionalidad añade una vista de detalle al panel de Gmail del AI Workspace Manager. Actualmente, la lista de correos (`GmailPanel`) muestra filas con remitente, asunto, snippet, badges de categoría, etiquetas y fecha, pero hacer clic en un correo no produce ninguna acción. Este feature implementa un panel deslizante desde la derecha que muestra el contenido completo del correo seleccionado, con acciones rápidas, navegación por teclado y diseño responsive.

## Glosario

- **Panel_Detalle**: Panel lateral deslizante que se abre desde el lado derecho de la pantalla para mostrar el contenido completo de un correo electrónico seleccionado.
- **Lista_Correos**: Componente existente (`GmailPanel`) que muestra las filas de correos con información resumida.
- **Correo_Activo**: El correo electrónico actualmente seleccionado y visible en el Panel_Detalle.
- **Cabeceras**: Metadatos del correo: remitente (From), destinatario (To), fecha (Date) y asunto (Subject).
- **Cuerpo_Correo**: Contenido completo del correo en formato texto plano o HTML sanitizado.
- **Clasificación_IA**: Resultado de clasificar un correo mediante el endpoint `/gmail/email/{msg_id}/classify`, que retorna categoría, acción sugerida y etiquetas.
- **Acciones_Correo**: Conjunto de operaciones disponibles sobre un correo: archivar, eliminar, etiquetar y clasificar con IA.
- **Navegación_Teclado**: Capacidad de controlar el Panel_Detalle mediante atajos de teclado (Escape, flechas arriba/abajo).

## Requisitos

### Requisito 1: Apertura del Panel de Detalle

**Historia de Usuario:** Como usuario, quiero hacer clic en un correo de la lista para ver su contenido completo en un panel lateral, de modo que pueda leer el correo sin salir de la vista de lista.

#### Criterios de Aceptación

1. WHEN el usuario hace clic en una fila de la Lista_Correos, THE Panel_Detalle SHALL abrirse deslizándose desde el lado derecho de la pantalla mostrando el Correo_Activo.
2. WHEN el Panel_Detalle se abre, THE Lista_Correos SHALL permanecer visible y accesible al lado izquierdo del Panel_Detalle.
3. WHEN el usuario hace clic en un correo diferente mientras el Panel_Detalle está abierto, THE Panel_Detalle SHALL reemplazar el contenido con el nuevo Correo_Activo.
4. THE Panel_Detalle SHALL mostrar un botón de cierre visible en la esquina superior del panel.
5. WHEN el usuario hace clic en el botón de cierre, THE Panel_Detalle SHALL cerrarse con una animación de deslizamiento hacia la derecha.

### Requisito 2: Visualización de Cabeceras del Correo

**Historia de Usuario:** Como usuario, quiero ver las cabeceras completas del correo seleccionado, de modo que pueda identificar quién envió el correo, a quién fue dirigido y cuándo.

#### Criterios de Aceptación

1. THE Panel_Detalle SHALL mostrar el campo "From" (remitente) del Correo_Activo en la sección de Cabeceras.
2. THE Panel_Detalle SHALL mostrar el campo "To" (destinatario) del Correo_Activo en la sección de Cabeceras.
3. THE Panel_Detalle SHALL mostrar el campo "Date" (fecha) del Correo_Activo en la sección de Cabeceras.
4. THE Panel_Detalle SHALL mostrar el campo "Subject" (asunto) del Correo_Activo como título principal de la sección de Cabeceras.

### Requisito 3: Visualización del Cuerpo del Correo

**Historia de Usuario:** Como usuario, quiero leer el contenido completo del correo, de modo que pueda entender el mensaje sin tener que abrir Gmail directamente.

#### Criterios de Aceptación

1. WHEN el Panel_Detalle se abre, THE Panel_Detalle SHALL realizar una petición al endpoint `/gmail/email/{msg_id}` para obtener el Cuerpo_Correo completo.
2. WHEN el endpoint retorna contenido HTML, THE Panel_Detalle SHALL renderizar el HTML de forma sanitizada, eliminando scripts y contenido potencialmente peligroso.
3. WHEN el endpoint retorna contenido en texto plano, THE Panel_Detalle SHALL mostrar el texto preservando saltos de línea y espaciado.
4. WHEN el Cuerpo_Correo está vacío, THE Panel_Detalle SHALL mostrar un mensaje indicando que el correo no tiene contenido textual.

### Requisito 4: Estado de Carga

**Historia de Usuario:** Como usuario, quiero ver un indicador de carga mientras se obtiene el contenido del correo, de modo que sepa que la aplicación está procesando mi solicitud.

#### Criterios de Aceptación

1. WHILE el Panel_Detalle está obteniendo el contenido del Correo_Activo desde el endpoint, THE Panel_Detalle SHALL mostrar un indicador de carga (spinner) en lugar del Cuerpo_Correo.
2. WHEN la petición al endpoint finaliza con éxito, THE Panel_Detalle SHALL reemplazar el indicador de carga con el contenido del correo.
3. IF la petición al endpoint falla, THEN THE Panel_Detalle SHALL mostrar un mensaje de error descriptivo con la opción de reintentar la carga.

### Requisito 5: Clasificación y Etiquetas

**Historia de Usuario:** Como usuario, quiero ver la categoría y etiquetas del correo seleccionado en el panel de detalle, de modo que pueda conocer la clasificación del correo de un vistazo.

#### Criterios de Aceptación

1. WHEN el Correo_Activo tiene una clasificación existente en la caché local, THE Panel_Detalle SHALL mostrar el badge de categoría y las etiquetas correspondientes.
2. WHEN el Correo_Activo no tiene clasificación en la caché local, THE Panel_Detalle SHALL mostrar el área de clasificación vacía sin badge.

### Requisito 6: Acciones sobre el Correo

**Historia de Usuario:** Como usuario, quiero poder archivar, eliminar, etiquetar o clasificar con IA el correo desde el panel de detalle, de modo que pueda gestionar mis correos sin volver a la lista.

#### Criterios de Aceptación

1. THE Panel_Detalle SHALL mostrar botones para las siguientes Acciones_Correo: archivar, eliminar, etiquetar y clasificar con IA.
2. WHEN el usuario hace clic en el botón "Archivar", THE Panel_Detalle SHALL enviar la petición de archivado y mostrar una notificación toast de confirmación.
3. WHEN el usuario hace clic en el botón "Eliminar", THE Panel_Detalle SHALL mostrar un diálogo de confirmación antes de ejecutar la eliminación.
4. WHEN el usuario confirma la eliminación, THE Panel_Detalle SHALL enviar la petición de eliminación, cerrar el Panel_Detalle y actualizar la Lista_Correos.
5. WHEN el usuario hace clic en el botón "Clasificar con IA", THE Panel_Detalle SHALL enviar la petición al endpoint de Clasificación_IA y actualizar los badges de categoría y etiquetas con el resultado.
6. WHILE una acción está en ejecución, THE Panel_Detalle SHALL deshabilitar el botón correspondiente y mostrar un indicador de progreso en el botón.

### Requisito 7: Navegación por Teclado

**Historia de Usuario:** Como usuario, quiero navegar entre correos y cerrar el panel usando el teclado, de modo que pueda gestionar mis correos de forma eficiente sin depender del ratón.

#### Criterios de Aceptación

1. WHILE el Panel_Detalle está abierto, WHEN el usuario presiona la tecla Escape, THE Panel_Detalle SHALL cerrarse.
2. WHILE el Panel_Detalle está abierto, WHEN el usuario presiona la tecla flecha arriba, THE Panel_Detalle SHALL mostrar el correo anterior en la Lista_Correos filtrada.
3. WHILE el Panel_Detalle está abierto, WHEN el usuario presiona la tecla flecha abajo, THE Panel_Detalle SHALL mostrar el correo siguiente en la Lista_Correos filtrada.
4. WHEN el Correo_Activo es el primer correo de la lista y el usuario presiona flecha arriba, THE Panel_Detalle SHALL mantener el Correo_Activo sin cambios.
5. WHEN el Correo_Activo es el último correo de la lista y el usuario presiona flecha abajo, THE Panel_Detalle SHALL mantener el Correo_Activo sin cambios.

### Requisito 8: Diseño Responsive

**Historia de Usuario:** Como usuario en dispositivo móvil, quiero que el panel de detalle ocupe toda la pantalla en pantallas pequeñas, de modo que pueda leer los correos cómodamente.

#### Criterios de Aceptación

1. WHILE la ventana del navegador tiene un ancho menor o igual a 768px, THE Panel_Detalle SHALL ocupar el 100% del ancho de la pantalla, superponiéndose a la Lista_Correos.
2. WHILE la ventana del navegador tiene un ancho mayor a 768px, THE Panel_Detalle SHALL ocupar un ancho fijo que permita ver parcialmente la Lista_Correos al lado izquierdo.
3. WHILE el Panel_Detalle está en modo pantalla completa (móvil), THE Panel_Detalle SHALL mostrar un botón "Volver" prominente para regresar a la Lista_Correos.
