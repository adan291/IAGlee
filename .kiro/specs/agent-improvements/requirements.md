# Documento de Requisitos — Agent Improvements

## Introducción

El panel de agentes actual (`AgentsPanel.jsx`) permite ejecutar tareas de los agentes de Email, Drive y Command, pero carece de historial de ejecuciones, logs detallados, configuración de parámetros, y feedback visual del progreso. Esta funcionalidad mejora la experiencia del panel de agentes con historial persistente, logs en tiempo real, configuración por agente, y un flujo de ejecución más transparente.

## Glosario

- **Panel_Agentes**: Componente React `AgentsPanel.jsx` que muestra los agentes disponibles y permite ejecutar tareas.
- **Historial_Ejecuciones**: Registro persistente de todas las ejecuciones de agentes con resultados.
- **Log_Agente**: Registro detallado paso a paso de lo que hace un agente durante una ejecución.
- **Config_Agente**: Parámetros configurables por agente (max_emails, confirmación automática, etc.).

## Requisitos

### Requisito 1: Historial de ejecuciones

**User Story:** Como usuario, quiero ver el historial de todas las ejecuciones de agentes, para poder revisar qué se hizo y cuándo.

#### Criterios de Aceptación

1. THE Panel_Agentes SHALL mostrar una pestaña "Historial" con las últimas 50 ejecuciones de agentes.
2. EACH entrada del Historial_Ejecuciones SHALL mostrar: nombre del agente, tarea ejecutada, fecha/hora, duración, resultado (éxito/error/parcial), y número de items procesados.
3. THE Historial_Ejecuciones SHALL persistir en la base de datos SQLite existente (`app/cache.py`).
4. WHEN el usuario hace clic en una entrada del historial, THE Panel_Agentes SHALL mostrar los detalles completos de esa ejecución.

### Requisito 2: Logs detallados de ejecución

**User Story:** Como usuario, quiero ver paso a paso lo que hace un agente mientras se ejecuta, para entender el proceso y detectar problemas.

#### Criterios de Aceptación

1. WHILE un agente está ejecutándose, THE Panel_Agentes SHALL mostrar un panel de Log_Agente con los pasos en tiempo real.
2. EACH paso del Log_Agente SHALL mostrar: timestamp, acción realizada, item afectado, y resultado del paso.
3. WHEN la ejecución termina, THE Log_Agente SHALL mostrar un resumen final con contadores (procesados, éxitos, fallos).
4. THE Log_Agente SHALL ser scrollable y auto-scroll al último paso.

### Requisito 3: Configuración por agente

**User Story:** Como usuario, quiero poder configurar los parámetros de cada agente, para adaptar su comportamiento a mis necesidades.

#### Criterios de Aceptación

1. EACH agente en el Panel_Agentes SHALL tener un botón de configuración (⚙️) que abre un formulario de parámetros.
2. THE Config_Agente para EmailAgent SHALL incluir: max_emails (1-50), confirmación automática (sí/no), categorías a procesar.
3. THE Config_Agente para DriveAgent SHALL incluir: max_files (1-100), tipos de archivo a incluir/excluir.
4. THE Config_Agente SHALL persistir en localStorage y aplicarse automáticamente en cada ejecución.

### Requisito 4: Tarjetas de agente mejoradas

**User Story:** Como usuario, quiero ver información más clara sobre cada agente, para entender qué puede hacer cada uno antes de ejecutarlo.

#### Criterios de Aceptación

1. EACH tarjeta de agente SHALL mostrar: nombre, descripción, lista de tareas disponibles, estado (idle/running/error), y última ejecución.
2. WHEN un agente está ejecutándose, THE tarjeta SHALL mostrar una barra de progreso y el paso actual.
3. THE tarjeta SHALL mostrar un badge con el número de ejecuciones exitosas del día.

### Requisito 5: Ejecución programada

**User Story:** Como usuario, quiero poder programar ejecuciones automáticas de agentes, para automatizar tareas recurrentes.

#### Criterios de Aceptación

1. EACH agente SHALL tener una opción "Programar" que permite configurar ejecución periódica (cada hora, cada día, cada semana).
2. THE sistema SHALL usar el scheduler existente (`APScheduler`) para ejecutar las tareas programadas.
3. WHEN una tarea programada se ejecuta, THE sistema SHALL crear una entrada en el Historial_Ejecuciones y una Notificación con el resultado.
4. THE Panel_Agentes SHALL mostrar un indicador visual cuando un agente tiene ejecución programada activa.
