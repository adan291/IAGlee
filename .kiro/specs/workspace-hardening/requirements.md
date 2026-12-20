# Documento de Requisitos — Workspace Hardening

## Introducción

Este documento define los requisitos para endurecer el AI Workspace Manager, abordando cinco áreas de mejora identificadas durante una revisión de código: validación de configuración al arranque, confirmación de acciones destructivas, manejo de errores en servicios de Google API, registro del hook de limpieza diaria, y rate limiting en endpoints de IA.

## Glosario

- **Sistema**: La aplicación AI Workspace Manager (backend FastAPI + frontend React).
- **Módulo_Config**: El módulo `app/config.py` que carga variables de entorno.
- **Servicio_Gmail**: El módulo `app/gmail_service.py` que interactúa con la API de Gmail.
- **Servicio_Drive**: El módulo `app/drive_service.py` que interactúa con la API de Google Drive.
- **Motor_Hooks**: La instancia global de `HookEngine` en `app/hooks/hook_engine.py`.
- **Hook_Limpieza_Diaria**: La función `daily_cleanup` en `app/hooks/daily_cleanup.py`.
- **Motor_IA**: El módulo `app/ai_engine.py` que gestiona las llamadas a Gemini y Ollama.
- **Cargador_Steering**: El módulo `app/steering/loader.py` que lee `rules.yaml`.
- **Reglas_Steering**: El archivo `app/steering/rules.yaml` con la configuración de comportamiento de agentes.
- **Diálogo_Confirmación**: Componente del frontend que solicita confirmación explícita del usuario antes de ejecutar una acción destructiva.
- **Endpoint_IA**: Cualquier endpoint HTTP del backend que invoque al Motor_IA (clasificación, comandos naturales, agentes que usan IA).
- **Acción_Destructiva**: Operación que elimina correos, archivos o duplicados de forma irreversible o semi-irreversible (papelera).
- **Variable_Crítica**: Variable de entorno sin la cual el Sistema no puede funcionar correctamente (GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, y GEMINI_API_KEY cuando AI_PROVIDER es "gemini").

## Requisitos

### Requisito 1: Validación de configuración al arranque

**User Story:** Como desarrollador, quiero que la aplicación valide las variables de entorno críticas al iniciar, para detectar configuraciones incompletas antes de que causen errores en tiempo de ejecución.

#### Criterios de Aceptación

1. WHEN el Sistema arranca, THE Módulo_Config SHALL verificar que GOOGLE_CLIENT_ID contiene un valor no vacío.
2. WHEN el Sistema arranca, THE Módulo_Config SHALL verificar que GOOGLE_CLIENT_SECRET contiene un valor no vacío.
3. WHILE AI_PROVIDER tiene el valor "gemini", WHEN el Sistema arranca, THE Módulo_Config SHALL verificar que GEMINI_API_KEY contiene un valor no vacío.
4. IF alguna Variable_Crítica está ausente o vacía, THEN THE Módulo_Config SHALL lanzar una excepción con un mensaje que identifique cada variable faltante por nombre.
5. WHILE AI_PROVIDER tiene el valor "ollama", THE Módulo_Config SHALL permitir que GEMINI_API_KEY esté ausente sin generar error.

### Requisito 2: Confirmación de acciones destructivas

**User Story:** Como usuario, quiero que el sistema me pida confirmación antes de eliminar correos, archivos o duplicados, para evitar pérdidas accidentales de datos.

#### Criterios de Aceptación

1. THE Cargador_Steering SHALL leer el campo `confirm_deletes` de la sección `agent_limits` en las Reglas_Steering y exponerlo al resto del Sistema.
2. WHILE `confirm_deletes` es `true`, WHEN el usuario solicita una Acción_Destructiva, THE Sistema SHALL responder con una vista previa de los elementos afectados sin ejecutar la eliminación.
3. WHILE `confirm_deletes` es `true`, WHEN el usuario confirma la vista previa, THE Sistema SHALL ejecutar la eliminación y retornar el resultado.
4. WHILE `confirm_deletes` es `false`, WHEN el usuario solicita una Acción_Destructiva, THE Sistema SHALL ejecutar la eliminación directamente sin paso de confirmación.
5. WHEN el usuario solicita una Acción_Destructiva desde el frontend, THE Diálogo_Confirmación SHALL mostrar la cantidad de elementos a eliminar y solicitar confirmación explícita.
6. WHEN el usuario cancela el Diálogo_Confirmación, THE Sistema SHALL abortar la Acción_Destructiva sin modificar datos.
7. THE Sistema SHALL aplicar el flujo de confirmación a las siguientes operaciones: eliminación de correos spam (`clean_spam`), eliminación de duplicados en Drive (`remove_duplicates`), y eliminación individual de correos o archivos.

### Requisito 3: Manejo de errores en servicios de Google API

**User Story:** Como desarrollador, quiero que los errores de las APIs de Google se capturen, registren y retornen con contexto, para facilitar el diagnóstico de problemas.

#### Criterios de Aceptación

1. WHEN una llamada a la API de Gmail falla, THE Servicio_Gmail SHALL capturar la excepción, registrar el error con el nombre de la operación y el identificador del recurso afectado, y relanzar una excepción con contexto descriptivo.
2. WHEN una llamada a la API de Drive falla, THE Servicio_Drive SHALL capturar la excepción, registrar el error con el nombre de la operación y el identificador del recurso afectado, y relanzar una excepción con contexto descriptivo.
3. IF la API de Google retorna un error HTTP 401 (credenciales inválidas), THEN THE Servicio_Gmail SHALL incluir en el mensaje de error una indicación de que el usuario necesita re-autenticarse.
4. IF la API de Google retorna un error HTTP 401 (credenciales inválidas), THEN THE Servicio_Drive SHALL incluir en el mensaje de error una indicación de que el usuario necesita re-autenticarse.
5. IF la API de Google retorna un error HTTP 403 (permisos insuficientes), THEN THE Servicio_Gmail SHALL incluir en el mensaje de error el scope o permiso faltante.
6. IF la API de Google retorna un error HTTP 403 (permisos insuficientes), THEN THE Servicio_Drive SHALL incluir en el mensaje de error el scope o permiso faltante.
7. IF la API de Google retorna un error HTTP 429 (rate limit), THEN THE Servicio_Gmail SHALL incluir en el mensaje de error una indicación de que se ha excedido la cuota de la API.
8. IF la API de Google retorna un error HTTP 429 (rate limit), THEN THE Servicio_Drive SHALL incluir en el mensaje de error una indicación de que se ha excedido la cuota de la API.

### Requisito 4: Registro y programación del hook de limpieza diaria

**User Story:** Como usuario, quiero que la limpieza diaria de newsletters y duplicados se ejecute automáticamente, para mantener mi workspace organizado sin intervención manual.

#### Criterios de Aceptación

1. WHEN el Sistema arranca, THE Motor_Hooks SHALL registrar el Hook_Limpieza_Diaria para el evento "daily_cleanup".
2. THE Sistema SHALL exponer un mecanismo de programación que dispare el evento "daily_cleanup" de forma periódica (configurable, por defecto cada 24 horas).
3. WHEN el evento "daily_cleanup" se dispara, THE Hook_Limpieza_Diaria SHALL ejecutar la limpieza de newsletters y la detección de duplicados.
4. IF el Hook_Limpieza_Diaria falla durante la ejecución, THEN THE Motor_Hooks SHALL registrar el error en el log de hooks y continuar la operación del Sistema sin interrupciones.
5. THE Sistema SHALL permitir disparar el evento "daily_cleanup" manualmente a través del endpoint existente `/hooks/trigger/daily_cleanup`.

### Requisito 5: Rate limiting en endpoints de IA

**User Story:** Como desarrollador, quiero limitar la tasa de peticiones a los endpoints que usan IA, para respetar el límite de 15 req/min de Gemini y proteger el sistema de abuso.

#### Criterios de Aceptación

1. THE Sistema SHALL aplicar rate limiting a todos los Endpoint_IA que invoquen al Motor_IA.
2. THE Sistema SHALL limitar las peticiones a los Endpoint_IA a un máximo de 15 peticiones por minuto por usuario.
3. IF un usuario excede el límite de peticiones, THEN THE Sistema SHALL responder con código HTTP 429 y un cuerpo JSON que incluya el campo `retry_after` con los segundos restantes hasta que se permita la siguiente petición.
4. THE Sistema SHALL aplicar rate limiting a los siguientes endpoints: `/gmail/email/{msg_id}/classify`, `/gmail/auto-organize`, `/drive/auto-organize`, `/agents/email`, `/agents/drive`, `/agents/command`, `/agents/command/plan`, `/command`, y `/mcp/execute`.
5. WHILE el Motor_IA está usando Ollama como provider activo, THE Sistema SHALL mantener el rate limiting activo con el mismo límite, para evitar picos de carga al volver a Gemini.
