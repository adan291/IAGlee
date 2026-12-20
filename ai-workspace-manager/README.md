# AI Workspace Manager 🧠

Gestiona tu Gmail, Outlook, Google Drive y OneDrive con IA. Clasifica correos, organiza archivos, detecta duplicados y ejecuta comandos en lenguaje natural.

## ✨ Características principales

- **Zero-config auth**: Conecta Gmail u Outlook con un solo clic
- **Modo Rápido (Overlay)**: Acciones con un botón sin abrir el dashboard completo
- **Multi-proveedor**: Google (Gmail + Drive) y Microsoft (Outlook + OneDrive)
- **IA integrada**: Gemini (gratis) + Ollama (local, fallback)
- **Agentes autónomos**: Email, Drive y Comandos en lenguaje natural
- **Quick Actions**: Limpiar inbox, auto-etiquetar, organizar — todo con un clic

## Arquitectura

```
Backend (FastAPI)                    Frontend (React + Vite)
├── app/                             ├── src/
│   ├── main.py          API         │   ├── App.jsx          Dashboard
│   ├── auth.py          OAuth       │   ├── api.js           API client
│   ├── gmail_service.py Gmail API   │   ├── components/
│   ├── drive_service.py Drive API   │   │   ├── GmailPanel    Correos
│   ├── ai_engine.py     Motor IA    │   │   ├── DrivePanel    Archivos
│   ├── agents/          Agentes     │   │   ├── AgentsPanel   Control
│   │   ├── base_agent   Base        │   │   ├── OverlayWidget Modo Rápido
│   │   ├── email_agent  Gmail       │   │   ├── ConnectionsPanel Conexiones
│   │   ├── drive_agent  Drive       │   │   └── QuickActionsBar Acciones IA
│   │   └── command_agent Planificador
│   ├── providers/       Multi-proveedor
│   │   ├── base.py      Interfaces abstractas
│   │   ├── google/      Gmail + Drive
│   │   └── microsoft/   Outlook + OneDrive
│   ├── skills/          Skills reutilizables
│   ├── hooks/           Eventos automáticos
│   ├── steering/        Reglas YAML
│   └── mcp/             Model Context Protocol
```

## Setup rápido

### 1. Google Cloud
1. Crea proyecto en [Google Cloud Console](https://console.cloud.google.com)
2. Habilita **Gmail API** y **Google Drive API**
3. Crea credenciales OAuth 2.0 (Web application)
4. Redirect URI: `http://localhost:8000/auth/callback`

### 2. Microsoft (opcional, para Outlook/OneDrive)
1. Registra app en [Azure Portal](https://portal.azure.com)
2. Permisos: Mail.ReadWrite, Files.ReadWrite.All, User.Read
3. Redirect URI: `http://localhost:8000/auth/microsoft/callback`

### 3. Variables de entorno
```bash
cp .env.example .env
# Edita con tus credenciales
```

Además de las credenciales OAuth, genera estas dos claves y ponlas en `.env`:

```bash
# Cifra los tokens guardados en data/cache.db (si la pierdes, hay que reconectar las cuentas)
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# Clave de la API local; el proxy de Vite la envía sola
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### 4. Backend
```bash
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
pytest                          # tests
```

### 5. Frontend
Usa siempre la app desde http://localhost:3000: el proxy de Vite añade la API key.
Las llamadas directas a :8000 (incluido /docs) devuelven 401.

```bash
cd frontend
pnpm install
pnpm dev
pnpm test
```

### 6. Usar
1. Abre http://localhost:3000
2. Haz clic en **Conectar con Gmail** o **Conectar con Outlook**
3. Usa el **Modo Rápido** (⚡) para acciones con un clic
4. O navega el dashboard completo para control total

## Modo Rápido (Overlay Widget)

El botón **⚡ Modo Rápido** en el header activa una interfaz compacta con:
- 🧹 Limpiar Inbox (archivar promos, eliminar spam)
- 🏷️ Auto-etiquetar (clasificar con IA)
- 📂 Organizar Drive (mover archivos a carpetas)
- 🔍 Buscar duplicados
- 📧 Organizar Gmail
- 🤖 Comando rápido en lenguaje natural

Ideal para uso diario sin necesidad de abrir el dashboard completo.

## API Docs
http://localhost:8000/docs
