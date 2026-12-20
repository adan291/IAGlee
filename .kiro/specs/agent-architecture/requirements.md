# AI Workspace Manager - Agent Architecture

## Requirement

Transformar el AI Workspace Manager de un sistema monolítico a una arquitectura de agentes especializados con capacidades de planificación, ejecución autónoma y extensibilidad via MCP.

## User Stories

### US-1: Email Agent
Como usuario, quiero que un agente especializado gestione mi Gmail automáticamente, clasificando correos, archivando newsletters, etiquetando facturas y limpiando spam.

**Acceptance Criteria:**
- [ ] El Email Agent clasifica correos en categorías (factura, newsletter, trabajo, personal, spam, importante)
- [ ] Ejecuta acciones automáticas según reglas de steering (archivar, etiquetar, eliminar)
- [ ] Reporta un resumen de acciones realizadas
- [ ] Respeta las reglas de steering configuradas

### US-2: Drive Agent
Como usuario, quiero que un agente especializado organice mi Google Drive, detectando duplicados, creando estructura de carpetas y moviendo archivos.

**Acceptance Criteria:**
- [ ] El Drive Agent clasifica archivos por tipo y sugiere carpetas
- [ ] Detecta y reporta duplicados
- [ ] Crea estructura de carpetas automáticamente
- [ ] Mueve archivos a carpetas sugeridas por la IA

### US-3: Command Agent (Planner)
Como usuario, quiero dar instrucciones en lenguaje natural y que un agente planificador descomponga la tarea en pasos y los ejecute usando los agentes especializados.

**Acceptance Criteria:**
- [ ] Interpreta comandos en lenguaje natural
- [ ] Genera un plan de ejecución con pasos ordenados
- [ ] Delega cada paso al agente correspondiente
- [ ] Reporta progreso y resultado de cada paso

### US-4: Skills reutilizables
Como desarrollador, quiero tener skills reutilizables que encapsulen operaciones comunes.

**Acceptance Criteria:**
- [ ] Skill: clean_newsletters - Archiva newsletters automáticamente
- [ ] Skill: organize_drive - Organiza archivos por tipo
- [ ] Skill: save_invoices - Guarda adjuntos de facturas en Drive
- [ ] Skill: remove_duplicates - Elimina archivos duplicados

### US-5: Hooks automáticos
Como usuario, quiero que ciertos eventos disparen acciones automáticas.

**Acceptance Criteria:**
- [ ] Hook: on_new_email - Clasifica correos nuevos automáticamente
- [ ] Hook: daily_cleanup - Limpieza diaria programada
- [ ] Hook: weekly_drive_organizer - Organización semanal de Drive

### US-6: Steering Rules
Como usuario, quiero configurar reglas que controlen el comportamiento de los agentes.

**Acceptance Criteria:**
- [ ] Reglas YAML para clasificación de correos
- [ ] Reglas para organización de Drive
- [ ] Los agentes respetan las reglas configuradas

### US-7: MCP Server
Como desarrollador, quiero exponer las herramientas via Model Context Protocol para integración con otros sistemas.

**Acceptance Criteria:**
- [ ] MCP server expone herramientas de Gmail
- [ ] MCP server expone herramientas de Drive
- [ ] MCP server expone herramientas de agentes
- [ ] Compatible con clientes MCP estándar

### US-8: Frontend - Panel de Agentes
Como usuario, quiero ver el estado de los agentes, ejecutar skills y ver logs de actividad.

**Acceptance Criteria:**
- [ ] Nuevo tab "Agentes" en el frontend
- [ ] Visualización de estado de cada agente
- [ ] Botones para ejecutar skills
- [ ] Log de actividad con acciones realizadas
