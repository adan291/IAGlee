# Requirements Document

## Introduction

Esta funcionalidad añade la categorización automática de correos mediante IA al AI Workspace Manager, con foco prioritario en cuentas de Hotmail/Outlook (Microsoft). El objetivo principal es que la organización del correo sea extremadamente simple para el usuario final: la categorización ocurre de forma automática y sin fricción, sin que el usuario tenga que configurar reglas, crear etiquetas manualmente ni repetir acciones. El sistema asigna a cada correo una categoría significativa proveniente de una taxonomía predeterminada, la persiste para evitar reprocesamiento y la refleja en la cuenta nativa del proveedor (categorías de Microsoft para Outlook, etiquetas para Gmail).

La funcionalidad respeta y reutiliza la arquitectura existente:

- **Multi-proveedor**: opera contra la interfaz abstracta `EmailProvider` y resuelve credenciales mediante el `Credential_Resolver` definido en la spec `multi-account-providers`, sin acoplarse a un proveedor concreto.
- **IA con fallback**: usa el `ai_engine.py` con Gemini (principal, gratis) y Ollama (respaldo local, gratis), reutilizando `classify_email` y el manejo de `RateLimitError`.
- **Persistencia**: reutiliza la tabla `classifications` de `cache.db`, ya preparada para multi-proveedor con la columna `provider_id`.

Esta spec **complementa** y no duplica:

- `ai-quick-actions`: cubre acciones manuales disparadas por botones (Limpiar, Auto-etiquetar, Organizar) con vista previa y prompts personalizados. Esta spec se centra en la categorización **automática y sin configuración**, no en acciones manuales por clic.
- `multi-account-providers`: cubre la conexión simultánea y el ciclo de vida de tokens. Esta spec **consume** esa infraestructura, no la redefine.

## Glossary

- **Sistema_Categorizacion**: Módulo backend (FastAPI) que orquesta la categorización automática de correos, invoca al Motor_IA, aplica categorías mediante el proveedor y persiste resultados.
- **Motor_IA**: Módulo `ai_engine.py` que envía prompts a Gemini (principal) o a Ollama (respaldo local) y retorna respuestas JSON. Expone `classify_email` y `analyze_emails_batch`.
- **Proveedor_Email**: Implementación de la interfaz abstracta `EmailProvider` (`app/providers/base.py`) que lista correos y aplica etiquetas/categorías. Incluye Outlook y Gmail.
- **Proveedor_Outlook**: Implementación concreta `OutlookProvider` (`app/providers/microsoft/outlook.py`) que usa Microsoft Graph API y representa las categorías como categorías nativas de Microsoft (Outlook categories).
- **Categoria**: Etiqueta significativa asignada a un correo, perteneciente a la Taxonomia_Predeterminada (por ejemplo "Facturas", "Trabajo", "Personal").
- **Taxonomia_Predeterminada**: Conjunto fijo de categorías incluido de fábrica que permite categorizar sin configuración del usuario.
- **Almacen_Clasificaciones**: Capa de persistencia (tabla `classifications` en `cache.db`) que guarda la Categoria de cada correo, indexada por identificador de correo e Identificador_Proveedor.
- **Resolver_Credenciales**: Mecanismo `Credential_Resolver` (`app/providers/credential_resolver.py`) que resuelve las credenciales OAuth correctas para un proveedor dado.
- **Identificador_Proveedor**: Cadena única que identifica un proveedor conectado (por ejemplo "outlook", "google").
- **Panel_Categorias**: Componente frontend (React) que muestra la Categoria de cada correo, permite filtrar por Categoria y permite corregir la Categoria de un correo.

## Requirements

### Requirement 1: Categorización automática sin configuración

**User Story:** Como usuario de Hotmail/Outlook, quiero que mis correos se clasifiquen automáticamente sin tener que configurar nada, para mantener mi bandeja organizada sin esfuerzo.

#### Acceptance Criteria

1. WHEN un usuario abre la bandeja de entrada de un Proveedor_Email conectado, THE Sistema_Categorizacion SHALL identificar todos los correos visibles en la bandeja de entrada que no tienen una Categoria registrada en el Almacen_Clasificaciones, procesándolos en lotes de hasta 100 correos.
2. WHEN existen correos sin Categoria registrada, THE Sistema_Categorizacion SHALL solicitar al Motor_IA una Categoria para cada correo usando el remitente, el asunto y los primeros 10.000 caracteres del cuerpo del correo, dentro de un tiempo límite de 30 segundos por correo y sin requerir configuración previa del usuario.
3. WHEN el Motor_IA retorna una Categoria válida perteneciente a la Taxonomia_Predeterminada para un correo, THE Sistema_Categorizacion SHALL asignar esa Categoria a ese correo.
4. WHILE la categorización automática está en progreso, THE Panel_Categorias SHALL mostrar un indicador de progreso con la cantidad de correos procesados y la cantidad de correos pendientes, sin bloquear la interacción del usuario con la bandeja de entrada.
5. WHEN la categorización automática finaliza para un correo, THE Sistema_Categorizacion SHALL persistir la Categoria asignada en el Almacen_Clasificaciones dentro de un tiempo límite de 5 segundos.
6. IF el indicador de progreso no logra mostrarse, THEN THE Sistema_Categorizacion SHALL continuar la categorización automática hasta completarla.
7. IF el Motor_IA no responde dentro del tiempo límite de 30 segundos o retorna un error, THEN THE Sistema_Categorizacion SHALL asignar al correo la Categoria "Otro", continuar con los correos restantes y registrar el correo para reintento posterior.
8. IF el Motor_IA retorna una Categoria que no pertenece a la Taxonomia_Predeterminada, THEN THE Sistema_Categorizacion SHALL asignar al correo la Categoria "Otro" y continuar con los correos restantes.
9. IF la persistencia de una Categoria en el Almacen_Clasificaciones falla, THEN THE Sistema_Categorizacion SHALL conservar el correo en estado no categorizado, reintentar la persistencia hasta 3 veces y, si todos los reintentos fallan, mostrar una indicación de error sin detener la categorización de los demás correos.

### Requirement 2: Taxonomía de categorías predeterminada

**User Story:** Como usuario, quiero un conjunto de categorías significativas disponibles desde el inicio, para no tener que definir mis propias reglas ni etiquetas.

#### Acceptance Criteria

1. THE Sistema_Categorizacion SHALL ofrecer una Taxonomia_Predeterminada compuesta exactamente por las siete categorías "Facturas", "Trabajo", "Personal", "Newsletters", "Promociones", "Importante" y "Otro", sin admitir categorías adicionales.
2. WHEN el Motor_IA retorna una Categoria cuyo nombre coincide con una categoría de la Taxonomia_Predeterminada (comparación sin distinción de mayúsculas/minúsculas y omitiendo espacios iniciales y finales), THE Sistema_Categorizacion SHALL asignar esa Categoria de la Taxonomia_Predeterminada al correo.
3. IF el Motor_IA retorna una Categoria cuyo nombre no coincide con ninguna categoría de la Taxonomia_Predeterminada tras la comparación sin distinción de mayúsculas/minúsculas y omitiendo espacios iniciales y finales, THEN THE Sistema_Categorizacion SHALL asignar la Categoria "Otro" al correo.
4. THE Sistema_Categorizacion SHALL asignar exactamente una Categoria de la Taxonomia_Predeterminada a cada correo enviado para categorización.
5. IF el Motor_IA falla, no responde dentro de 30 segundos, o retorna una respuesta sin Categoria para un correo, THEN THE Sistema_Categorizacion SHALL asignar la Categoria "Otro" al correo.
6. IF el Motor_IA falla, no responde dentro de 30 segundos, o retorna una respuesta sin Categoria para un correo, THEN THE Sistema_Categorizacion SHALL registrar una indicación de error que señale el uso de la categoría de respaldo "Otro".

### Requirement 3: Soporte prioritario para Outlook/Hotmail (Microsoft)

**User Story:** Como usuario que trabaja con Hotmail/Outlook, quiero que las categorías asignadas se reflejen en mi cuenta de Microsoft, para verlas también en el cliente nativo de Outlook.

#### Acceptance Criteria

1. WHERE el Identificador_Proveedor es "outlook", THE Sistema_Categorizacion SHALL aplicar cada Categoria como una categoría nativa de Microsoft mediante el Proveedor_Outlook dentro de un tiempo límite de 5 segundos por correo.
2. WHEN el Sistema_Categorizacion aplica una Categoria a un correo de Outlook, THE Proveedor_Outlook SHALL conservar todas las categorías previamente asignadas al correo y añadir la nueva Categoria únicamente si no está ya presente, sin generar duplicados.
3. WHERE el Identificador_Proveedor es "outlook", THE Proveedor_Outlook SHALL asignar la Categoria sin requerir la creación previa de la categoría en la cuenta de Microsoft.
4. WHEN se consulta un correo de Outlook que ya tiene una Categoria aplicada, THE Proveedor_Outlook SHALL incluir esa Categoria en la lista de etiquetas devuelta para el correo.
5. IF el Proveedor_Outlook no logra recuperar o conservar las categorías existentes de un correo tras un máximo de 3 intentos, THEN THE Sistema_Categorizacion SHALL cancelar la aplicación de la nueva Categoria, conservar el correo sin cambios y devolver una indicación de error que señale que la categorización no pudo completarse.
6. IF la Categoria a aplicar tiene un nombre vacío o que excede 255 caracteres, THEN THE Sistema_Categorizacion SHALL rechazar la aplicación de esa Categoria, conservar el correo sin cambios y devolver una indicación de error que identifique la Categoria inválida.

### Requirement 4: Aplicación no destructiva e idempotente de categorías

**User Story:** Como usuario, quiero que la categorización solo etiquete mis correos y nunca los borre, para mantener la organización sin riesgo de perder información.

#### Acceptance Criteria

1. THE Sistema_Categorizacion SHALL restringir sus operaciones sobre los correos exclusivamente a la aplicación de Categorias mediante el Proveedor_Email, sin ejecutar eliminación, vaciado de papelera, movimiento a papelera, archivado ni modificación del contenido de los correos.
2. WHEN el Sistema_Categorizacion aplica una Categoria que ya está asignada a un correo, THE Proveedor_Email SHALL mantener exactamente una instancia de esa Categoria en el correo, sin crear duplicados.
3. WHEN la categorización automática se ejecuta sobre un correo que ya tiene una Categoria registrada en el Almacen_Clasificaciones, THE Sistema_Categorizacion SHALL reutilizar la Categoria registrada en lugar de invocar nuevamente al Motor_IA.
4. IF una solicitud de categorización incluye una operación de eliminación, vaciado de papelera o movimiento a papelera de correos, THEN THE Sistema_Categorizacion SHALL rechazar la solicitud con el código de error "OPERATION_NOT_ALLOWED", conservar todos los correos sin eliminarlos ni moverlos, y devolver al solicitante una indicación de error que identifique la operación rechazada.
5. IF el Proveedor_Email no logra aplicar una Categoria a un correo, THEN THE Sistema_Categorizacion SHALL conservar el correo sin modificaciones y devolver una indicación de error que identifique el correo y la Categoria afectados.

### Requirement 5: Persistencia y consistencia de clasificaciones

**User Story:** Como usuario, quiero que las categorías asignadas se recuerden entre sesiones, para no reprocesar los mismos correos cada vez que abro la bandeja.

#### Acceptance Criteria

1. THE Almacen_Clasificaciones SHALL almacenar cada Categoria asociada al identificador del correo y al Identificador_Proveedor de origen.
2. WHEN el Sistema_Categorizacion guarda una Categoria y luego recupera la clasificación del mismo correo y el mismo Identificador_Proveedor, THE Almacen_Clasificaciones SHALL retornar una Categoria cuyo valor sea idéntico al de la Categoria almacenada.
3. WHEN se solicitan clasificaciones para un Identificador_Proveedor específico, THE Almacen_Clasificaciones SHALL retornar únicamente las clasificaciones asociadas a ese Identificador_Proveedor, y SHALL retornar un conjunto vacío cuando no exista ninguna clasificación asociada a ese Identificador_Proveedor.
4. THE Almacen_Clasificaciones SHALL mantener como máximo un registro de Categoria por cada combinación de identificador de correo e Identificador_Proveedor, tanto al crear como al reemplazar una clasificación.
5. THE Almacen_Clasificaciones SHALL permitir recuperar una Categoria previamente almacenada para un correo y un Identificador_Proveedor aunque no se haya guardado durante la sesión actual.
6. IF no existe ninguna Categoria almacenada para la combinación de identificador de correo e Identificador_Proveedor solicitada, THEN THE Almacen_Clasificaciones SHALL retornar un resultado vacío que indique la ausencia de clasificación, sin crear ningún registro.
7. IF falla el almacenamiento o el reemplazo de una Categoria, THEN THE Almacen_Clasificaciones SHALL conservar sin modificar el registro previamente almacenado para esa combinación de identificador de correo e Identificador_Proveedor e indicar el fallo a quien originó la solicitud.

### Requirement 6: Fallback de IA, lotes y límites de uso

**User Story:** Como usuario, quiero que la categorización siga funcionando aunque el servicio principal de IA falle o se sature, para no quedarme sin organización del correo.

#### Acceptance Criteria

1. WHEN una solicitud al Motor_IA con Gemini alcanza el límite de peticiones, no responde dentro de 30 segundos, o se agota, THE Sistema_Categorizacion SHALL iniciar el reintento de la categorización usando Ollama como respaldo local dentro de un tiempo límite de 5 segundos.
2. IF Gemini y Ollama están inaccesibles, THEN THE Sistema_Categorizacion SHALL retornar un error con el código "AI_UNAVAILABLE" que identifique a ambos servicios como no disponibles y SHALL conservar la Categoria previamente asignada a cada correo sin modificarla.
3. WHILE el Sistema_Categorizacion procesa correos, THE Sistema_Categorizacion SHALL respetar el límite de 15 peticiones por minuto del Motor_IA, encolando las peticiones que excedan el límite hasta el siguiente intervalo de 60 segundos.
4. IF el Motor_IA retorna una respuesta con formato JSON inválido para un correo, THEN THE Sistema_Categorizacion SHALL asignar la Categoria "Otro" a ese correo, continuar procesando los correos restantes del lote y registrar el incidente en el log sin exponer credenciales.
5. IF el Motor_IA retorna un error de límite de peticiones, THEN THE Sistema_Categorizacion SHALL retornar el código "RATE_LIMITED" junto con el tiempo estimado de espera, expresado en segundos, antes del siguiente intento.
6. IF el Motor_IA con Gemini retorna un error transitorio, THEN THE Sistema_Categorizacion SHALL reintentar la solicitud hasta un máximo de 3 veces antes de conmutar a Ollama.

### Requirement 7: Integración con la arquitectura multi-proveedor

**User Story:** Como usuario con una o varias cuentas conectadas, quiero que la categorización funcione sobre cualquier proveedor conectado priorizando Outlook, respetando la arquitectura multi-proveedor existente.

#### Acceptance Criteria

1. THE Sistema_Categorizacion SHALL obtener las credenciales del proveedor objetivo mediante el Resolver_Credenciales usando el Identificador_Proveedor.
2. WHEN una solicitud de categorización incluye un parámetro de proveedor cuyo valor corresponde a un proveedor conectado al perfil del usuario, THE Sistema_Categorizacion SHALL categorizar únicamente los correos del proveedor especificado.
3. IF el proveedor especificado no está conectado al perfil del usuario, THEN THE Sistema_Categorizacion SHALL retornar un estado HTTP 401 junto con el código de error "PROVIDER_NOT_CONNECTED" en la misma respuesta.
4. THE Sistema_Categorizacion SHALL invocar las operaciones de obtención y categorización de correos exclusivamente a través de los métodos definidos por la interfaz Proveedor_Email, sin referencias directas a clases de implementaciones concretas.
5. THE Sistema_Categorizacion SHALL incluir el campo "provider" en cada resultado de categorización indicando el Identificador_Proveedor de origen del correo.
6. WHEN una solicitud de categorización no incluye un parámetro de proveedor, THE Sistema_Categorizacion SHALL seleccionar como proveedor objetivo a Outlook si está conectado al perfil del usuario, y en caso contrario el primer proveedor conectado disponible.
7. IF el Resolver_Credenciales no logra obtener credenciales válidas para el proveedor objetivo, THEN THE Sistema_Categorizacion SHALL abortar la categorización sin modificar los correos y retornar una respuesta con un código de error que indique el fallo de credenciales del proveedor.
8. IF el proveedor objetivo está conectado pero su servicio de correo no responde, THEN THE Sistema_Categorizacion SHALL abortar la categorización para ese proveedor sin alterar los correos y retornar una respuesta con un código de error que indique la indisponibilidad del proveedor.

### Requirement 8: Visualización y corrección mínima en el frontend

**User Story:** Como usuario, quiero ver la categoría de cada correo y poder corregirla con un solo clic si hace falta, manteniendo la interacción al mínimo.

#### Acceptance Criteria

1. THE Panel_Categorias SHALL mostrar, junto a cada correo de la lista, una única insignia que indique el nombre de la Categoria asignada al correo.
2. WHEN el usuario selecciona una Categoria de la Taxonomia_Predeterminada en el control de filtro, THE Panel_Categorias SHALL mostrar únicamente los correos cuya Categoria asignada coincida con la Categoria seleccionada, dentro de los 2 segundos siguientes a la selección.
3. WHEN el usuario selecciona, mediante una única acción de selección, una Categoria distinta para un correo, THE Sistema_Categorizacion SHALL aplicar la Categoria seleccionada mediante el Proveedor_Email dentro de los 5 segundos siguientes a la selección.
4. IF la actualización del Almacen_Clasificaciones falla después de aplicar la Categoria mediante el Proveedor_Email, THEN THE Sistema_Categorizacion SHALL conservar la Categoria aplicada en el Proveedor_Email, registrar el fallo de persistencia en el log y presentar al usuario una indicación de error que señale que el cambio no se guardó de forma persistente.
5. WHEN el usuario abre la bandeja de entrada por primera vez, THE Panel_Categorias SHALL mostrar las Categorias asignadas automáticamente sin requerir pasos de configuración adicionales por parte del usuario (cero pasos de configuración).
6. WHILE la categorización automática de un correo no ha finalizado y el correo no tiene una Categoria asignada, THE Panel_Categorias SHALL mostrar el estado "Sin categorizar" para ese correo.
7. WHEN la Categoria ha sido aplicada correctamente mediante el Proveedor_Email, THE Sistema_Categorizacion SHALL actualizar la Categoria correspondiente en el Almacen_Clasificaciones.
8. WHEN la actualización de la Categoria de un correo se completa correctamente, THE Panel_Categorias SHALL actualizar la insignia mostrada para reflejar la nueva Categoria y presentar al usuario una indicación de éxito.
9. IF no existen correos cuya Categoria coincida con la Categoria seleccionada en el control de filtro, THEN THE Panel_Categorias SHALL mostrar un estado vacío que indique que no hay correos en esa Categoria.

### Requirement 9: Endpoint de categorización con respuestas consistentes

**User Story:** Como desarrollador del frontend, quiero un endpoint con respuestas consistentes para disparar y consultar la categorización, para integrarlo de forma fiable con la interfaz.

#### Acceptance Criteria

1. WHEN el endpoint de categorización procesa una solicitud con éxito, THE Sistema_Categorizacion SHALL responder en un máximo de 30 segundos con la estructura {"status": "ok", "data": {...}, "message": "..."}, donde el campo "data" contiene la lista de correos categorizados con la categoría asignada a cada correo.
2. IF el procesamiento de la categorización falla, THEN THE Sistema_Categorizacion SHALL responder con la estructura {"status": "error", "detail": "...", "code": "ERROR_CODE"} indicando el motivo del fallo, y SHALL preservar el estado previo de los correos sin aplicar ningún cambio de categorización.
3. WHEN la categorización se completa de forma parcial, es decir, con al menos un correo categorizado con éxito y al menos un correo omitido, THE Sistema_Categorizacion SHALL incluir en la respuesta la lista de correos categorizados con éxito y la lista de correos omitidos, indicando para cada correo omitido un motivo de omisión legible.
4. WHEN el endpoint de categorización recibe un parámetro de proveedor, THE Sistema_Categorizacion SHALL validar que el parámetro de proveedor corresponde a un proveedor conectado antes de aplicar el filtro por proveedor.
5. IF la validación del parámetro de proveedor no es concluyente porque el estado de conexión del proveedor no puede verificarse, THEN THE Sistema_Categorizacion SHALL continuar el procesamiento de la categorización aplicando el comportamiento por defecto sobre todos los proveedores conectados.
6. IF el parámetro de proveedor está presente pero no corresponde a ningún proveedor conectado, THEN THE Sistema_Categorizacion SHALL responder con la estructura {"status": "error", "detail": "...", "code": "ERROR_CODE"} indicando que el proveedor no es válido, sin aplicar la categorización.
