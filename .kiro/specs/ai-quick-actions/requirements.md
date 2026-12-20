# Documento de Requisitos — AI Quick Actions

## Introducción

Esta funcionalidad añade botones de acción rápida con prompts de IA dedicados al panel de Gmail del AI Workspace Manager. Actualmente la app tiene un botón genérico "Organizar" y una barra de comandos en lenguaje natural, pero el usuario necesita acciones más específicas, visibles y fáciles de usar para tareas comunes de gestión de correo. Las acciones incluyen limpieza de correos, auto-etiquetado inteligente, organización con vista previa, y la posibilidad de crear acciones personalizadas con prompts propios.

## Glosario

- **Sistema_QuickActions**: Módulo backend (FastAPI) que expone los endpoints de acciones rápidas y ejecuta los prompts de IA correspondientes.
- **Panel_QuickActions**: Componente React en el panel de Gmail que muestra los botones de acción rápida al usuario.
- **Motor_IA**: Módulo `ai_engine.py` que envía prompts a Gemini o Ollama y retorna respuestas JSON.
- **Acción_Rápida**: Configuración que asocia un nombre, icono, prompt de IA y comportamiento a un botón visible en el panel de Gmail.
- **Acción_Predefinida**: Acción rápida incluida por defecto en el sistema (limpieza, auto-etiquetado, auto-organización).
- **Acción_Personalizada**: Acción rápida creada por el usuario con un prompt de IA propio.
- **Vista_Previa**: Resumen de las acciones que el sistema planea ejecutar, presentado al usuario antes de confirmar.
- **Servicio_Gmail**: Módulo `gmail_service.py` que interactúa con la API de Gmail para listar, etiquetar, archivar y eliminar correos.

## Requisitos

### Requisito 1: Limpieza de correos

**User Story:** Como usuario, quiero un botón dedicado para limpiar mi bandeja de correos (archivar promociones antiguas, eliminar spam, limpiar newsletters), para poder mantener mi inbox ordenado con un solo clic.

#### Criterios de Aceptación

1. WHEN el usuario pulsa el botón "Limpiar", THE Sistema_QuickActions SHALL analizar los correos del inbox usando el Motor_IA para identificar correos candidatos a limpieza (promociones antiguas, spam, newsletters no deseados).
2. WHEN el análisis de limpieza finaliza, THE Panel_QuickActions SHALL mostrar una Vista_Previa con la lista de correos a limpiar, agrupados por tipo de acción (archivar, eliminar), indicando el asunto y remitente de cada correo.
3. WHEN el usuario confirma la limpieza desde la Vista_Previa, THE Sistema_QuickActions SHALL ejecutar las acciones correspondientes (archivar o eliminar) sobre cada correo identificado.
4. WHEN la limpieza se completa, THE Panel_QuickActions SHALL mostrar un resumen con el número de correos archivados, eliminados y el total procesado.
5. IF el Motor_IA no está disponible (Gemini y Ollama inaccesibles), THEN THE Sistema_QuickActions SHALL retornar un error con código "AI_UNAVAILABLE" y un mensaje descriptivo.
6. IF el usuario cancela la Vista_Previa, THEN THE Sistema_QuickActions SHALL descartar el plan de limpieza sin modificar ningún correo.

### Requisito 2: Auto-etiquetado inteligente

**User Story:** Como usuario, quiero un botón que use IA para etiquetar automáticamente mis correos con categorías significativas (como "Facturas", "Trabajo", "Personal"), para poder encontrar y filtrar correos por contexto real y no solo por las categorías genéricas de Gmail.

#### Criterios de Aceptación

1. WHEN el usuario pulsa el botón "Auto-etiquetar", THE Sistema_QuickActions SHALL enviar los correos del inbox al Motor_IA para que sugiera etiquetas personalizadas basadas en el contenido, remitente y asunto de cada correo.
2. WHEN el Motor_IA retorna las etiquetas sugeridas, THE Panel_QuickActions SHALL mostrar una Vista_Previa con cada correo y la etiqueta propuesta, permitiendo al usuario revisar las asignaciones antes de aplicarlas.
3. WHEN el usuario confirma el auto-etiquetado, THE Sistema_QuickActions SHALL crear las etiquetas en Gmail (si no existen) usando el Servicio_Gmail y aplicarlas a los correos correspondientes.
4. THE Sistema_QuickActions SHALL procesar los correos en lotes para respetar el límite de 15 peticiones por minuto del Motor_IA.
5. IF una etiqueta sugerida por el Motor_IA ya existe en Gmail, THEN THE Sistema_QuickActions SHALL reutilizar la etiqueta existente en lugar de crear una duplicada.
6. IF el Motor_IA retorna una respuesta con formato inválido para un correo, THEN THE Sistema_QuickActions SHALL omitir ese correo del etiquetado y registrar el error en el log.

### Requisito 3: Auto-organización con vista previa

**User Story:** Como usuario, quiero que el botón de organizar me muestre un plan detallado de lo que va a hacer antes de ejecutar, para poder entender y controlar las acciones automáticas sobre mis correos.

#### Criterios de Aceptación

1. WHEN el usuario pulsa el botón "Organizar", THE Sistema_QuickActions SHALL generar un plan de organización que clasifique los correos y determine acciones (etiquetar, archivar, mantener) sin ejecutar ninguna acción.
2. WHEN el plan de organización está listo, THE Panel_QuickActions SHALL mostrar la Vista_Previa con cada correo, su clasificación propuesta, la acción sugerida y la etiqueta asignada.
3. WHEN el usuario confirma el plan de organización, THE Sistema_QuickActions SHALL ejecutar las acciones del plan sobre los correos correspondientes.
4. WHILE la organización está en progreso, THE Panel_QuickActions SHALL mostrar un indicador de progreso con el número de correos procesados sobre el total.
5. IF el usuario cancela la Vista_Previa del plan, THEN THE Sistema_QuickActions SHALL descartar el plan sin modificar ningún correo.
6. THE Panel_QuickActions SHALL permitir al usuario excluir correos individuales del plan antes de confirmar la ejecución.

### Requisito 4: Acciones personalizadas con prompts propios

**User Story:** Como usuario, quiero poder crear mis propios botones de acción rápida con prompts de IA personalizados (por ejemplo, "Encuentra todos los correos de Amazon y etiquétalos como Compras"), para poder automatizar tareas específicas de mi flujo de trabajo.

#### Criterios de Aceptación

1. WHEN el usuario abre el formulario de nueva acción personalizada, THE Panel_QuickActions SHALL mostrar campos para nombre, icono (emoji), prompt de IA y tipo de acción (etiquetar, archivar, eliminar, solo clasificar).
2. WHEN el usuario guarda una Acción_Personalizada, THE Sistema_QuickActions SHALL validar que el nombre no esté vacío, que el prompt tenga al menos 10 caracteres y que el tipo de acción sea válido, y persistir la acción en el almacenamiento local del navegador.
3. WHEN el usuario ejecuta una Acción_Personalizada, THE Sistema_QuickActions SHALL enviar el prompt personalizado al Motor_IA junto con los datos de los correos del inbox y mostrar una Vista_Previa con los resultados antes de ejecutar.
4. THE Panel_QuickActions SHALL mostrar las Acciones_Personalizadas del usuario junto a las Acciones_Predefinidas en la barra de acciones rápidas del panel de Gmail.
5. WHEN el usuario elimina una Acción_Personalizada, THE Panel_QuickActions SHALL remover el botón de la barra de acciones y eliminar la configuración del almacenamiento local.
6. IF el prompt personalizado produce una respuesta del Motor_IA con formato inesperado, THEN THE Sistema_QuickActions SHALL mostrar un mensaje de error indicando que el prompt debe ajustarse y no ejecutar ninguna acción.

### Requisito 5: Barra de acciones rápidas en el panel de Gmail

**User Story:** Como usuario, quiero ver los botones de acción rápida de forma prominente en el panel de Gmail, para poder acceder a las funciones de IA sin navegar a otras secciones.

#### Criterios de Aceptación

1. THE Panel_QuickActions SHALL renderizar una barra de acciones rápidas entre el toolbar existente y la lista de correos, mostrando las Acciones_Predefinidas ("Limpiar", "Auto-etiquetar", "Organizar") y las Acciones_Personalizadas del usuario.
2. WHILE una acción rápida está en ejecución, THE Panel_QuickActions SHALL deshabilitar el botón correspondiente y mostrar un indicador de carga (spinner) en lugar del icono.
3. WHILE una acción rápida está en ejecución, THE Panel_QuickActions SHALL mantener habilitados los demás botones de acción que no estén en ejecución.
4. THE Panel_QuickActions SHALL incluir un botón "+" al final de la barra para abrir el formulario de creación de Acciones_Personalizadas.
5. WHEN el usuario pasa el cursor sobre un botón de acción rápida, THE Panel_QuickActions SHALL mostrar un tooltip con la descripción de la acción.

### Requisito 6: Gestión de errores y rate limiting

**User Story:** Como usuario, quiero recibir mensajes claros cuando una acción falla o cuando se alcanza el límite de peticiones de IA, para poder entender qué pasó y cuándo reintentar.

#### Criterios de Aceptación

1. IF el Motor_IA retorna un error de rate limit (código 429), THEN THE Sistema_QuickActions SHALL retornar un error con código "RATE_LIMITED" e incluir el tiempo estimado de espera antes de reintentar.
2. IF una acción rápida falla parcialmente (algunos correos procesados, otros no), THEN THE Sistema_QuickActions SHALL retornar un resultado parcial indicando los correos procesados con éxito y los que fallaron, junto con el motivo del fallo.
3. THE Sistema_QuickActions SHALL aplicar rate limiting de 15 peticiones por minuto en los endpoints de acciones rápidas, consistente con los límites del tier gratuito de Gemini.
4. WHEN una acción rápida que involucra eliminación de correos requiere confirmación, THE Panel_QuickActions SHALL mostrar un diálogo de confirmación usando el componente ConfirmDialog existente antes de proceder.
5. IF el usuario no está autenticado (sin credenciales de Google OAuth), THEN THE Sistema_QuickActions SHALL retornar un error HTTP 401 con el mensaje "No autenticado. Ve a /auth/login primero."
