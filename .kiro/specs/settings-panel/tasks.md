# Plan de Implementación: Settings Panel

## Resumen

Implementar panel de configuración con secciones de cuenta, IA, preferencias y datos. Backend con endpoints de gestión de caché y config de IA. Frontend con panel de pestañas.

## Tareas

- [ ] 1. Crear módulo `app/settings_service.py`
  - [ ] 1.1 Implementar `get_cache_stats()`
    - Consultar SQLite: tamaño DB, conteo tokens, email_cache, classifications
    - _Requisitos: 5.1_

  - [ ] 1.2 Implementar `clear_email_cache()`, `clear_classifications()`, `clear_all_cache()`
    - Operaciones DELETE en SQLite por tabla
    - _Requisitos: 5.2, 5.3_

  - [ ] 1.3 Implementar `export_user_data(credentials)`
    - Exportar clasificaciones y config como JSON
    - _Requisitos: 5.4_

  - [ ] 1.4 Implementar `update_ai_config(provider, gemini_key, ollama_url)`
    - Actualizar config de IA en runtime sin reiniciar
    - _Requisitos: 3.2, 3.5_

  - [ ]* 1.5 Test de propiedad: limpieza reduce contadores (P3)
    - **Valida: Requisito 5.2**

- [ ] 2. Crear endpoints en `app/main.py`
  - GET /settings/cache-stats
  - DELETE /settings/cache/emails, /cache/classifications, /cache/all
  - GET /settings/export
  - POST /settings/ai-config
  - GET /settings/account
  - _Requisitos: 1.1, 2.1, 3.1, 5.1_

- [ ] 3. Checkpoint — Verificar backend settings

- [ ] 4. Crear componente `SettingsPanel.jsx`
  - [ ] 4.1 Tab Cuenta
    - Email, foto, permisos, botones desconectar/reconectar
    - _Requisitos: 2.1, 2.2, 2.3_

  - [ ] 4.2 Tab IA
    - Provider activo, status, API key enmascarada, Ollama URL, switch provider
    - _Requisitos: 3.1, 3.2, 3.3, 3.4, 3.5_

  - [ ] 4.3 Tab Preferencias
    - Tema (claro/oscuro/sistema), densidad, items por página
    - Aplicar inmediatamente, persistir en localStorage
    - _Requisitos: 4.1, 4.2_

  - [ ] 4.4 Tab Datos
    - Stats de caché, botones limpiar (con ConfirmDialog), exportar
    - _Requisitos: 5.1, 5.2, 5.3, 5.4_

  - [ ]* 4.5 Test de propiedad: preferencias round-trip (P1)
    - **Valida: Requisito 4.2**

  - [ ]* 4.6 Test de propiedad: API key enmascarada (P4)
    - Solo últimos 4 caracteres visibles
    - **Valida: Requisito 3.3**

- [ ] 5. Implementar tema oscuro en `styles.css`
  - Variables CSS alternativas para tema oscuro
  - Media query para tema "sistema"
  - _Requisitos: 4.1_

- [ ] 6. Integrar en `App.jsx`
  - Botón ⚙️ en header, abre SettingsPanel
  - _Requisitos: 1.1, 1.2, 1.3_

- [ ] 7. Añadir funciones API en `frontend/src/api.js`
  - `getCacheStats()`, `clearCache(type)`, `exportData()`, `updateAIConfig(config)`, `getAccount()`

- [ ] 8. Añadir estilos en `styles.css`
  - Panel de settings, formularios, tabs, tema oscuro

- [ ] 9. Checkpoint final — Verificar integración completa

## Notas

- Tareas con `*` son opcionales para MVP
- El tema oscuro usa CSS custom properties (ya parcialmente definidas)
- La API key nunca se envía completa al frontend, solo enmascarada
