import { useState, useEffect, lazy, Suspense } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from './api'
import { useAuthStore } from './stores/useAuthStore'
import { useToastStore } from './stores/useToastStore'
import { useStatsStore } from './stores/useStatsStore'
import ErrorBoundary from './components/ErrorBoundary'
import Toast from './components/Toast'
import LoadingSpinner from './components/ui/LoadingSpinner'
import { useLocalStorage } from './hooks/useLocalStorage'

// Lazy loading de paneles pesados
const GmailPanel = lazy(() => import('./components/GmailPanel'))
const DrivePanel = lazy(() => import('./components/DrivePanel'))
const AgentsPanel = lazy(() => import('./components/AgentsPanel'))
const ConnectionsPanel = lazy(() => import('./components/ConnectionsPanel'))
const OverlayWidget = lazy(() => import('./components/OverlayWidget'))

export default function App() {
  const { connected, checking, aiStatus, checkAuth, setConnected, resetAI } = useAuthStore()
  const addToast = useToastStore((s) => s.addToast)
  const stats = useStatsStore()

  const [tab, setTab] = useState('gmail')
  const [command, setCommand] = useState('')
  const [commandResult, setCommandResult] = useState(null)
  const [commandLoading, setCommandLoading] = useState(false)
  const [overlayMode, setOverlayMode] = useState(false)

  const [searchParams, setSearchParams] = useSearchParams()

  // Detectar callback OAuth exitoso
  useEffect(() => {
    if (searchParams.get('auth') === 'success') {
      const provider = searchParams.get('provider') || 'google'
      addToast(`✅ Conectado con ${provider === 'google' ? 'Google' : 'Microsoft'}`, 'success')
      setSearchParams({}, { replace: true })
    }
  }, [searchParams, setSearchParams, addToast])

  // Check auth al montar
  useEffect(() => {
    checkAuth()
  }, [checkAuth])

  const handleCommand = async () => {
    if (!command.trim()) return
    const instruction = command
    setCommand('')
    setCommandLoading(true)
    addToast('Procesando comando...', 'info')
    try {
      const result = await api.sendCommand(instruction)
      setCommandResult(result)
      addToast(`Comando ejecutado: ${result?.summary || 'completado'}`, 'success')
    } catch (e) {
      setCommandResult({ error: e.message })
      addToast(`Error: ${e.message}`, 'error')
    }
    setCommandLoading(false)
  }

  if (checking) {
    return (
      <div className="login-screen">
        <LoadingSpinner message="Conectando..." />
      </div>
    )
  }

  if (!connected) {
    return (
      <div className="login-screen">
        <LoginCard />
        <Toast />
      </div>
    )
  }

  return (
    <div className="app">
      <header className="header">
        <div className="header-left">
          <h1>🧠 <span>AI</span> Workspace Manager</h1>
          <span className="version-badge">v0.4.0</span>
        </div>
        <div className="header-right">
          <button
            className={`btn sm ${overlayMode ? 'primary' : 'ghost'}`}
            onClick={() => setOverlayMode(!overlayMode)}
            title="Modo compacto: acciones rápidas flotantes"
          >
            {overlayMode ? '🖥️ Completo' : '⚡ Modo Rápido'}
          </button>
          <ThemeToggle />
          <AIStatusBadge
            status={aiStatus}
            onReset={async () => {
              const provider = await resetAI()
              addToast(`Provider reseteado a ${provider}`, 'success')
            }}
          />
          <button className="btn ghost sm" onClick={() => setConnected(false)}>
            Desconectar
          </button>
        </div>
      </header>

      {/* Overlay Widget Mode */}
      {overlayMode && (
        <ErrorBoundary>
          <Suspense fallback={<LoadingSpinner message="Cargando modo rápido..." />}>
            <OverlayWidget
              onClose={() => setOverlayMode(false)}
              onExpandAction={(action) => {
                setOverlayMode(false)
                setTab(action)
              }}
            />
          </Suspense>
        </ErrorBoundary>
      )}

      {/* Full Dashboard Mode */}
      {!overlayMode && (
        <>
          {/* Command Bar */}
          <div className="command-bar">
            <span className="icon">⚡</span>
            <input
              type="text"
              placeholder='Escribe un comando... ej: "Limpia mi Gmail de newsletters"'
              value={command}
              onChange={(e) => setCommand(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleCommand()}
              aria-label="Comando en lenguaje natural"
            />
            <button className="btn primary" onClick={handleCommand} disabled={commandLoading}>
              {commandLoading ? '⏳' : '→'} Ejecutar
            </button>
          </div>

          {/* Command Result */}
          {commandResult && (
            <CommandResult data={commandResult} onClose={() => setCommandResult(null)} />
          )}

          {/* Stats */}
          <div className="stats-grid">
            <StatCard icon="📧" label="Correos" value={stats.emails} variant="gmail" />
            <StatCard icon="📁" label="Archivos" value={stats.files} variant="drive" />
            <StatCard icon="⚠️" label="Duplicados" value={stats.duplicates} variant="dupes" />
            <StatCard icon="🤖" label="Agentes activos" value={3} variant="ai" />
          </div>

          {/* Tabs (patrón ARIA tablist: flechas para moverse entre pestañas) */}
          <div className="tabs" role="tablist" aria-label="Secciones">
            {TABS.map((t, i) => (
              <button
                key={t.id}
                id={`tab-${t.id}`}
                role="tab"
                aria-selected={tab === t.id}
                aria-controls="tab-panel"
                tabIndex={tab === t.id ? 0 : -1}
                className={`tab ${tab === t.id ? 'active' : ''}`}
                onClick={() => setTab(t.id)}
                onKeyDown={(e) => {
                  const delta = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
                  if (!delta) return
                  const next = TABS[(i + delta + TABS.length) % TABS.length]
                  setTab(next.id)
                  document.getElementById(`tab-${next.id}`)?.focus()
                }}
              >
                <span aria-hidden="true">{t.icon}</span> {t.label}
              </button>
            ))}
          </div>

          {/* Tab Content with Error Boundaries */}
          <div id="tab-panel" role="tabpanel" aria-labelledby={`tab-${tab}`}>
            <ErrorBoundary>
              <Suspense fallback={<LoadingSpinner message="Cargando panel..." />}>
                {tab === 'gmail' && <GmailPanel provider="google" />}
                {tab === 'outlook' && <GmailPanel provider="microsoft" />}
                {tab === 'drive' && <DrivePanel />}
                {tab === 'agents' && <AgentsPanel />}
                {tab === 'connections' && <ConnectionsPanel />}
              </Suspense>
            </ErrorBoundary>
          </div>
        </>
      )}

      <Toast />
    </div>
  )
}

// ─── Sub-componentes internos ────────────────────────────

const TABS = [
  { id: 'gmail', icon: '📧', label: 'Gmail' },
  { id: 'outlook', icon: '📨', label: 'Outlook' },
  { id: 'drive', icon: '📁', label: 'Drive' },
  { id: 'agents', icon: '🤖', label: 'Agentes' },
  { id: 'connections', icon: '🔗', label: 'Conexiones' },
]

const THEMES = [
  { id: 'system', icon: '🖥️', label: 'Tema del sistema' },
  { id: 'light', icon: '☀️', label: 'Tema claro' },
  { id: 'dark', icon: '🌙', label: 'Tema oscuro' },
]

function ThemeToggle() {
  const [theme, setTheme] = useLocalStorage('theme', 'system')

  useEffect(() => {
    const root = document.documentElement
    if (theme === 'system') delete root.dataset.theme
    else root.dataset.theme = theme
  }, [theme])

  const current = THEMES.find((t) => t.id === theme) || THEMES[0]
  const next = THEMES[(THEMES.indexOf(current) + 1) % THEMES.length]

  return (
    <button
      className="btn ghost sm"
      onClick={() => setTheme(next.id)}
      title={`${current.label}. Cambiar a: ${next.label.toLowerCase()}`}
      aria-label={`${current.label}. Pulsa para cambiar a ${next.label.toLowerCase()}`}
    >
      <span aria-hidden="true">{current.icon}</span>
    </button>
  )
}

function StatCard({ icon, label, value, variant }) {
  return (
    <div className={`stat-card ${variant}`}>
      <div className={`stat-icon ${variant}`}>{icon}</div>
      <div className="stat-info">
        <div className="number">{value}</div>
        <div className="label">{label}</div>
      </div>
    </div>
  )
}

function CommandResult({ data, onClose }) {
  const isError = data.error
  const steps = data.steps || []

  return (
    <div className="result-panel">
      <div className="result-header">
        <strong>{isError ? '❌ Error' : `✅ ${data.summary || 'Comando ejecutado'}`}</strong>
        <button className="btn ghost sm" onClick={onClose}>
          ✕
        </button>
      </div>
      <div className="result-body">
        {isError ? (
          <pre>{data.error}</pre>
        ) : steps.length > 0 ? (
          <div className="result-steps">
            {steps.map((step, i) => (
              <div key={i} className="result-step">
                <span className="step-icon">{step.success !== false ? '✅' : '❌'}</span>
                <span className="step-target">{step.target || step.action}</span>
                <span className="step-result">{step.result}</span>
              </div>
            ))}
          </div>
        ) : (
          <pre>{JSON.stringify(data, null, 2)}</pre>
        )}
      </div>
    </div>
  )
}

function AIStatusBadge({ status, onReset }) {
  if (!status) return null

  const isGemini = status.active_provider === 'gemini'
  const isFallback = status.active_provider !== status.configured_provider

  return (
    <div className="ai-status-badge" title={`Fallos Gemini: ${status.gemini_failures || 0}`}>
      <span className={`ai-dot ${isGemini ? 'gemini' : 'ollama'}`} />
      <span className="ai-provider-name">{isGemini ? 'Gemini' : 'Ollama'}</span>
      {isFallback && (
        <>
          <span className="ai-fallback-tag">fallback</span>
          <button className="btn ghost sm" onClick={onReset} title="Volver a Gemini">
            ↻
          </button>
        </>
      )}
    </div>
  )
}

function LoginCard() {
  return (
    <div className="login-card">
      <div className="logo">🧠</div>
      <h1>
        <span>AI</span> Workspace Manager
      </h1>
      <p>
        Conecta tu email y almacenamiento en la nube. Sin configuración, sin complicaciones.
      </p>
      <div className="features">
        <div className="feature">
          <div className="feature-icon" style={{ background: 'var(--danger-muted)' }}>
            📧
          </div>
          Clasifica y organiza correos automáticamente
        </div>
        <div className="feature">
          <div className="feature-icon" style={{ background: 'var(--info-muted)' }}>
            📁
          </div>
          Detecta duplicados y organiza Drive/OneDrive
        </div>
        <div className="feature">
          <div className="feature-icon" style={{ background: 'var(--success-muted)' }}>
            🤖
          </div>
          Agentes de IA que trabajan por ti
        </div>
        <div className="feature">
          <div className="feature-icon" style={{ background: 'var(--primary-muted)' }}>
            ⚡
          </div>
          Modo rápido: acciones con un solo clic
        </div>
      </div>
      <div className="login-buttons">
        <a href="/auth/login" className="btn login-btn google">
          <svg width="18" height="18" viewBox="0 0 24 24">
            <path
              fill="#4285F4"
              d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
            />
            <path
              fill="#34A853"
              d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
            />
            <path
              fill="#FBBC05"
              d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
            />
            <path
              fill="#EA4335"
              d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
            />
          </svg>
          Conectar con Gmail
        </a>
        <a href="/auth/microsoft/login" className="btn login-btn microsoft">
          <svg width="18" height="18" viewBox="0 0 24 24">
            <rect fill="#F25022" x="1" y="1" width="10" height="10" />
            <rect fill="#7FBA00" x="13" y="1" width="10" height="10" />
            <rect fill="#00A4EF" x="1" y="13" width="10" height="10" />
            <rect fill="#FFB900" x="13" y="13" width="10" height="10" />
          </svg>
          Conectar con Outlook
        </a>
      </div>
      <p className="login-hint">Solo necesitas hacer clic. Nosotros nos encargamos del resto.</p>
    </div>
  )
}
