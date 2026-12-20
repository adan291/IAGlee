---
inclusion: always
---

# AI Workspace Manager - Estándares del Proyecto

## Stack Tecnológico
- Backend: Python 3.11+ con FastAPI
- Frontend: React 18 con Vite
- IA: Google Gemini (principal, gratis) + Ollama (fallback local, gratis)
- APIs: Multi-proveedor (Google, Microsoft, extensible)
- Autenticación: OAuth 2.0 multi-proveedor

## Arquitectura Multi-Proveedor
- Interfaces abstractas en `app/providers/base.py` (EmailProvider, StorageProvider, AuthProvider)
- Registry central en `app/providers/__init__.py` para registrar y cambiar proveedores
- Implementaciones concretas en `app/providers/google/` y `app/providers/microsoft/`
- Los servicios legacy (`gmail_service.py`, `drive_service.py`) siguen funcionando como antes
- Los proveedores nuevos los envuelven como adaptadores
- Endpoint `/providers` para listar y `/providers/switch` para cambiar dinámicamente

## Arquitectura de Agentes
- Todos los agentes heredan de `BaseAgent` en `app/agents/base_agent.py`
- Los agentes usan steering rules de `app/steering/rules.yaml`
- Las skills son funciones reutilizables en `app/skills/`
- Los hooks se registran en `app/hooks/hook_engine.py`

## Convenciones de Código
- Python: snake_case para funciones y variables, PascalCase para clases
- Docstrings en español para funciones públicas
- Type hints en todas las funciones
- Manejo de errores con try/except y logging
- Los endpoints retornan siempre JSON con estructura consistente

## Estructura de Respuestas API
```python
# Éxito
{"status": "ok", "data": {...}, "message": "..."}

# Error
{"status": "error", "detail": "...", "code": "ERROR_CODE"}
```

## Reglas de Seguridad
- Nunca exponer credenciales en logs
- Validar todos los inputs del usuario
- Las acciones destructivas (delete) requieren confirmación
- Rate limiting en endpoints de IA
