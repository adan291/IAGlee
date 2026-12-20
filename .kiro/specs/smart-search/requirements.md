# Documento de Requisitos — Smart Search

## Introducción

Actualmente la app tiene búsquedas separadas en Gmail y Drive, cada una con un campo de texto simple. Esta funcionalidad implementa una búsqueda unificada inteligente que permite buscar simultáneamente en Gmail y Drive desde un solo campo, con sugerencias de autocompletado, filtros contextuales y resultados agrupados por fuente.

## Glosario

- **Barra_Búsqueda**: Componente React de búsqueda unificada que reemplaza la barra de comandos actual.
- **Motor_Búsqueda**: Módulo backend que coordina búsquedas en Gmail y Drive simultáneamente.
- **Resultado_Unificado**: Objeto que combina resultados de Gmail y Drive con metadatos de relevancia.
- **Sugerencia**: Autocompletado basado en búsquedas recientes y contactos frecuentes.
- **Filtro_Contextual**: Filtros que se adaptan según el tipo de resultado (correo vs archivo).

## Requisitos

### Requisito 1: Búsqueda unificada Gmail + Drive

**User Story:** Como usuario, quiero buscar en Gmail y Drive desde un solo campo, para encontrar información sin importar dónde esté almacenada.

#### Criterios de Aceptación

1. THE Barra_Búsqueda SHALL enviar la query simultáneamente a Gmail y Drive y mostrar resultados agrupados por fuente.
2. WHEN los resultados llegan, THE Barra_Búsqueda SHALL mostrar primero los correos (máximo 5) y luego los archivos (máximo 5), con opción de "Ver todos" por cada fuente.
3. THE Motor_Búsqueda SHALL implementar un endpoint `GET /search?q=...` que retorne `{emails: [...], files: [...], total_emails, total_files}`.
4. WHEN la query está vacía, THE Barra_Búsqueda SHALL mostrar las búsquedas recientes del usuario.

### Requisito 2: Sugerencias de autocompletado

**User Story:** Como usuario, quiero ver sugerencias mientras escribo, para encontrar lo que busco más rápido.

#### Criterios de Aceptación

1. WHEN el usuario escribe al menos 2 caracteres, THE Barra_Búsqueda SHALL mostrar sugerencias basadas en búsquedas recientes (almacenadas en localStorage, máximo 20).
2. THE Barra_Búsqueda SHALL mostrar sugerencias con un debounce de 300ms para evitar llamadas excesivas.
3. WHEN el usuario selecciona una sugerencia, THE Barra_Búsqueda SHALL ejecutar la búsqueda con ese texto.

### Requisito 3: Filtros contextuales

**User Story:** Como usuario, quiero poder filtrar los resultados de búsqueda por tipo, fecha y otros criterios, para refinar mis resultados.

#### Criterios de Aceptación

1. THE Barra_Búsqueda SHALL mostrar chips de filtro debajo del campo: "Solo Gmail", "Solo Drive", "Última semana", "Último mes", "Con adjuntos".
2. WHEN el usuario activa un filtro, THE Motor_Búsqueda SHALL aplicar el filtro a la query y actualizar los resultados.
3. THE Barra_Búsqueda SHALL permitir combinar múltiples filtros simultáneamente.

### Requisito 4: Resultados con acciones rápidas

**User Story:** Como usuario, quiero poder actuar sobre los resultados de búsqueda directamente, sin tener que navegar al panel correspondiente.

#### Criterios de Aceptación

1. WHEN el usuario pasa el cursor sobre un resultado de correo, THE Barra_Búsqueda SHALL mostrar acciones: "Abrir", "Archivar", "Clasificar con IA".
2. WHEN el usuario pasa el cursor sobre un resultado de archivo, THE Barra_Búsqueda SHALL mostrar acciones: "Abrir en Drive", "Previsualizar", "Eliminar".
3. WHEN el usuario ejecuta una acción desde los resultados, THE Barra_Búsqueda SHALL mostrar un toast con el resultado.

### Requisito 5: Navegación por teclado

**User Story:** Como usuario, quiero navegar los resultados de búsqueda con el teclado, para ser más eficiente.

#### Criterios de Aceptación

1. THE Barra_Búsqueda SHALL soportar navegación con flechas arriba/abajo entre resultados.
2. WHEN el usuario pulsa Enter sobre un resultado seleccionado, THE Barra_Búsqueda SHALL ejecutar la acción principal (abrir correo o archivo).
3. WHEN el usuario pulsa Escape, THE Barra_Búsqueda SHALL cerrar el dropdown de resultados.
