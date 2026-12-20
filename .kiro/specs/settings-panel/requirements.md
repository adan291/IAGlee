# Documento de Requisitos — Settings Panel

## Introducción

La app actualmente no tiene un panel de configuración centralizado. Las credenciales de OAuth se configuran por `.env`, el estado de IA se ve en un badge del header, y no hay forma de ajustar preferencias desde la interfaz. Esta funcionalidad añade un panel de configuración accesible desde el header con secciones para cuenta Google, proveedor de IA, preferencias de interfaz, y gestión de datos.

## Glosario

- **Panel_Config**: Componente React que muestra todas las opciones de configuración organizadas por secciones.
- **Sección_Cuenta**: Información de la cuenta Google conectada y opciones de sesión.
- **Sección_IA**: Configuración del proveedor de IA (Gemini/Ollama), API keys, y estado.
- **Sección_Preferencias**: Opciones de interfaz (tema, idioma, densidad).
- **Sección_Datos**: Gestión de caché, exportación de datos, y limpieza.

## Requisitos

### Requisito 1: Acceso al panel de configuración

**User Story:** Como usuario, quiero acceder a la configuración desde un botón en el header, para poder ajustar opciones sin buscar en archivos.

#### Criterios de Aceptación

1. THE header SHALL mostrar un botón/icono de configuración (⚙️) junto al botón de desconectar.
2. WHEN el usuario hace clic en el icono, THE Panel_Config SHALL abrirse como una vista completa (reemplazando el contenido principal) o como un modal grande.
3. THE Panel_Config SHALL organizarse en pestañas: "Cuenta", "IA", "Preferencias", "Datos".

### Requisito 2: Sección de cuenta Google

**User Story:** Como usuario, quiero ver la información de mi cuenta Google conectada y poder gestionar la sesión.

#### Criterios de Aceptación

1. THE Sección_Cuenta SHALL mostrar: email del usuario, foto de perfil (si disponible), fecha de conexión, y permisos otorgados (Gmail, Drive).
2. THE Sección_Cuenta SHALL incluir un botón "Desconectar" que revoca los tokens y redirige al login.
3. THE Sección_Cuenta SHALL incluir un botón "Reconectar" para renovar los permisos de OAuth.

### Requisito 3: Sección de proveedor de IA

**User Story:** Como usuario, quiero poder configurar y ver el estado del proveedor de IA desde la interfaz, para no tener que editar archivos .env.

#### Criterios de Aceptación

1. THE Sección_IA SHALL mostrar: proveedor activo (Gemini/Ollama), estado de conexión, número de fallos recientes, y uso de rate limit.
2. THE Sección_IA SHALL permitir cambiar entre Gemini y Ollama como proveedor principal.
3. THE Sección_IA SHALL mostrar un campo para la API key de Gemini con opción de actualizar (enmascarada con ***).
4. THE Sección_IA SHALL mostrar el estado de Ollama (conectado/desconectado) y la URL configurada.
5. WHEN el usuario cambia el proveedor, THE sistema SHALL aplicar el cambio inmediatamente sin reiniciar.

### Requisito 4: Sección de preferencias de interfaz

**User Story:** Como usuario, quiero personalizar la apariencia de la app, para adaptarla a mis gustos.

#### Criterios de Aceptación

1. THE Sección_Preferencias SHALL incluir: selector de tema (claro/oscuro/sistema), densidad de la interfaz (compacta/normal/espaciosa), y número de items por página por defecto.
2. WHEN el usuario cambia una preferencia, THE app SHALL aplicar el cambio inmediatamente y persistirlo en localStorage.
3. THE tema oscuro SHALL usar las variables CSS existentes con valores alternativos.

### Requisito 5: Sección de gestión de datos

**User Story:** Como usuario, quiero poder gestionar la caché y los datos almacenados, para liberar espacio o resolver problemas.

#### Criterios de Aceptación

1. THE Sección_Datos SHALL mostrar: tamaño de la caché SQLite, número de clasificaciones almacenadas, número de tokens guardados, y acciones personalizadas guardadas.
2. THE Sección_Datos SHALL incluir botones para: "Limpiar caché de correos", "Limpiar clasificaciones", "Limpiar todo", y "Exportar datos".
3. WHEN el usuario ejecuta una limpieza, THE sistema SHALL pedir confirmación con ConfirmDialog antes de proceder.
4. THE "Exportar datos" SHALL descargar un JSON con las clasificaciones y acciones personalizadas del usuario.
