import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { api } from '../api'
import { useToastStore } from '../stores/useToastStore'

interface OverlayWidgetProps {
  onClose: () => void
  onExpandAction: (tab: string) => void
}

interface QuickAction {
  id: string
  icon: string
  label: string
  description: string
  action: () => Promise<string>
}

export default function OverlayWidget({ onClose, onExpandAction }: OverlayWidgetProps) {
  const addToast = useToastStore((s) => s.addToast)

  const [loading, setLoading] = useState<Record<string, boolean>>({})
  const [commandInput, setCommandInput] = useState('')
  const [lastResult, setLastResult] = useState<string | null>(null)

  const commandMutation = useMutation({
    mutationFn: (instruction: string) => api.sendCommand(instruction),
    onSuccess: (result) => {
      const msg = `✅ ${result?.summary || 'Comando ejecutado'}`
      setLastResult(msg)
      addToast(msg, 'success')
      setCommandInput('')
    },
    onError: (e: Error) => {
      const msg = `❌ ${e.message}`
      setLastResult(msg)
      addToast(msg, 'error')
    },
  })

  const quickActions: QuickAction[] = [
    {
      id: 'clean-inbox', icon: '🧹', label: 'Limpiar Inbox',
      description: 'Archivar promos y eliminar spam',
      action: async () => {
        const plan = await api.quickActionClean(20)
        const result = await api.quickActionExecute(plan, [])
        return `✅ ${result.succeeded} correos procesados`
      },
    },
    {
      id: 'auto-label', icon: '🏷️', label: 'Auto-etiquetar',
      description: 'Clasificar correos con IA',
      action: async () => {
        const plan = await api.quickActionAutoLabel(20)
        const result = await api.quickActionExecute(plan, [])
        return `✅ ${result.succeeded} correos etiquetados`
      },
    },
    {
      id: 'organize-drive', icon: '📂', label: 'Organizar Drive',
      description: 'Mover archivos sueltos a carpetas',
      action: async () => {
        // Modo rápido: un clic, sin vista previa (la vista previa está en el panel de Drive)
        const result = await api.executeDriveOrganize('root', false, [])
        return `✅ ${result.moved} archivos organizados${result.failed ? `, ${result.failed} con error` : ''}`
      },
    },
    {
      id: 'find-dupes', icon: '🔍', label: 'Buscar duplicados',
      description: 'Encontrar archivos repetidos',
      action: async () => {
        const data = await api.getDuplicates()
        const count = Object.keys(data).length
        return `🔍 ${count} grupos de duplicados encontrados`
      },
    },
    {
      id: 'organize-gmail', icon: '📧', label: 'Organizar Gmail',
      description: 'Clasificar y mover correos',
      action: async () => {
        const result = await api.autoOrganizeGmail(20)
        return `✅ ${result.processed} correos organizados`
      },
    },
  ]

  const handleQuickAction = async (action: QuickAction) => {
    setLoading((prev) => ({ ...prev, [action.id]: true }))
    try {
      const result = await action.action()
      setLastResult(result)
      addToast(result, 'success')
    } catch (e) {
      const msg = `❌ Error: ${(e as Error).message}`
      setLastResult(msg)
      addToast(msg, 'error')
    }
    setLoading((prev) => ({ ...prev, [action.id]: false }))
  }

  return (
    <div className="overlay-widget">
      <div className="overlay-header">
        <h2>⚡ Acciones Rápidas</h2>
        <div className="overlay-header-actions">
          <button className="btn ghost sm" onClick={onClose} title="Volver al dashboard completo">🖥️ Expandir</button>
        </div>
      </div>

      <div className="overlay-grid">
        {quickActions.map((action) => (
          <button key={action.id} className={`overlay-action-btn${loading[action.id] ? ' loading' : ''}`}
            onClick={() => handleQuickAction(action)} disabled={loading[action.id]} title={action.description}>
            {loading[action.id] ? <span className="overlay-spinner" /> : <span className="overlay-action-icon">{action.icon}</span>}
            <span className="overlay-action-label">{action.label}</span>
          </button>
        ))}
      </div>

      <div className="overlay-command">
        <input type="text" placeholder='Comando rápido... ej: "Archiva newsletters"'
          value={commandInput} onChange={(e) => setCommandInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && commandMutation.mutate(commandInput)}
          disabled={commandMutation.isPending} aria-label="Comando rápido" />
        <button className="btn primary sm" onClick={() => commandMutation.mutate(commandInput)}
          disabled={commandMutation.isPending || !commandInput.trim()}>
          {commandMutation.isPending ? '⏳' : '→'}
        </button>
      </div>

      {lastResult && (
        <div className="overlay-result">
          <span>{lastResult}</span>
          <button className="btn ghost sm" onClick={() => setLastResult(null)}>✕</button>
        </div>
      )}

      <div className="overlay-links">
        <button className="overlay-link" onClick={() => onExpandAction('gmail')}>📧 Ver Gmail</button>
        <button className="overlay-link" onClick={() => onExpandAction('drive')}>📁 Ver Drive</button>
        <button className="overlay-link" onClick={() => onExpandAction('agents')}>🤖 Agentes</button>
      </div>
    </div>
  )
}
