# Documento de Requisitos — Dashboard Analytics

## Introducción

La app actualmente muestra 4 tarjetas de estadísticas básicas (correos, archivos, duplicados, agentes). Esta funcionalidad transforma el dashboard en un centro de analíticas con gráficos de uso, tendencias de correo, resumen de actividad de IA, y métricas de productividad que ayudan al usuario a entender y optimizar su workspace.

## Glosario

- **Dashboard**: Vista principal de la app que muestra estadísticas y gráficos.
- **Servicio_Analytics**: Módulo backend que calcula métricas y tendencias.
- **Gráfico_Tendencia**: Visualización de datos a lo largo del tiempo (línea o barras).
- **Tarjeta_Métrica**: Componente que muestra un valor numérico con tendencia y comparación.
- **Resumen_IA**: Panel que muestra la actividad reciente del motor de IA.

## Requisitos

### Requisito 1: Tarjetas de métricas mejoradas

**User Story:** Como usuario, quiero ver métricas más detalladas en el dashboard, para entender el estado de mi workspace de un vistazo.

#### Criterios de Aceptación

1. THE Dashboard SHALL mostrar tarjetas de métricas para: correos sin leer, correos clasificados hoy, archivos organizados esta semana, espacio usado en Drive, y acciones de IA ejecutadas.
2. EACH Tarjeta_Métrica SHALL mostrar el valor actual, un icono, y una tendencia (↑ o ↓) comparando con el período anterior.
3. THE Servicio_Analytics SHALL calcular las métricas usando datos de la caché SQLite y las APIs de Google.

### Requisito 2: Gráfico de actividad de correo

**User Story:** Como usuario, quiero ver un gráfico de cuántos correos recibo por día/semana, para entender mis patrones de comunicación.

#### Criterios de Aceptación

1. THE Dashboard SHALL mostrar un Gráfico_Tendencia con el volumen de correos recibidos en los últimos 7 días.
2. THE Gráfico_Tendencia SHALL usar barras con colores por categoría (trabajo, personal, promociones, etc.).
3. WHEN el usuario pasa el cursor sobre una barra, THE Gráfico_Tendencia SHALL mostrar un tooltip con el desglose por categoría.
4. THE Servicio_Analytics SHALL obtener los datos de correo agrupados por fecha usando la API de Gmail.

### Requisito 3: Resumen de actividad de IA

**User Story:** Como usuario, quiero ver qué ha hecho la IA por mí recientemente, para entender el valor que aporta.

#### Criterios de Aceptación

1. THE Dashboard SHALL mostrar un panel de Resumen_IA con las últimas 10 acciones ejecutadas por la IA.
2. EACH acción en el Resumen_IA SHALL mostrar: tipo de acción (clasificar, organizar, limpiar), número de items procesados, fecha/hora, y resultado (éxito/parcial/error).
3. THE Servicio_Analytics SHALL persistir un log de acciones de IA en la base de datos SQLite.

### Requisito 4: Distribución de correos por categoría

**User Story:** Como usuario, quiero ver cómo se distribuyen mis correos por categoría, para saber qué tipo de correos domina mi inbox.

#### Criterios de Aceptación

1. THE Dashboard SHALL mostrar un gráfico de dona/pie con la distribución de correos por categoría.
2. THE gráfico SHALL ser interactivo: al hacer clic en una categoría, filtra la vista de Gmail por esa categoría.
3. THE Servicio_Analytics SHALL calcular la distribución usando las clasificaciones almacenadas en caché.

### Requisito 5: Métricas de espacio en Drive

**User Story:** Como usuario, quiero ver cuánto espacio uso en Drive y cómo se distribuye por tipo de archivo, para gestionar mi almacenamiento.

#### Criterios de Aceptación

1. THE Dashboard SHALL mostrar una barra de progreso con el espacio usado vs disponible en Drive.
2. THE Dashboard SHALL mostrar un desglose del espacio por tipo de archivo (documentos, imágenes, videos, otros).
3. THE Servicio_Drive SHALL obtener la información de cuota usando la API de Google Drive (`about` endpoint).
