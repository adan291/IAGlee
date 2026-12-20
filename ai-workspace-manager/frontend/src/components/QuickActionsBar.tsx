import { useState } from 'react'
import { api } from '../api'
import { useToastStore } from '../stores/useToastStore'
import { useLocalStorage } from '../hooks/useLocalStorage'
import ActionPreviewDialog from './ActionPreviewDialog'
import type { CustomAction, QuickActionPlan } from '../types'

// ─── Validation ──────────────────────────────────────────

const VALID_ACTION_TYPES = ['label', 'archive', 'delete', 'classify'] as const
type ActionType = (typeof VALID_ACTION_TYPES)[number]

export function validateCustomAction({ name, prompt, actionType }: { name: string; prompt: string; actionType: string }) {
  const errors: string[] = []
  if (!name || !name.trim()) errors.push('El nombre es obligatorio')
  if (!prompt || prompt.length < 10) errors.push('El prompt debe tener al menos 10 caracteres')
  if (!VALID_ACTION_TYPES.includes(actionType as ActionType)) errors.push('Tipo de acción inválido')
  return { valid: errors.length === 0, errors }
}

export function loadCustomActions(): CustomAction[] {
  try {
    const raw = localStorage.getItem('quick_actions_custom')
    const parsed = JSON.parse(raw || '[]')
    return Array.isArray(parsed) ? parsed : []
  } catch { return [] }
}

export function saveCustomActions(actions: CustomAction[]) {
  localStorage.setItem('quick_actions_custom', JSON.stringify(actions))
}

export function deleteCustomAction(actions: CustomAction[], idToDelete: string): CustomAction[] {
  return actions.filter((a) => a.id !== idToDelete)
}

// ─── Predefined Actions ──────────────────────────────────

interface PredefinedAction {
  id: string; name: string; icon: string; description: string
  apiCall: () => Promise<QuickActionPlan>
}

const PREDEFINED_ACTIONS: PredefinedAction[] = [
  { id: 'clean', name: 'Limpiar', icon: '🧹', description: 'Archivar promociones y eliminar spam', apiCall: () => api.quickActionClean() },
  { id: 'auto-label', name: 'Auto-etiquetar', icon: '🏷️', description: 'Etiquetar correos con categorías inteligentes', apiCall: () => api.quickActionAutoLabel() },
  { id: 'organize', name: 'Organizar', icon: '📂', description: 'Organizar correos por tipo y prioridad', apiCall: () => api.quickActionOrganize() },
]

// ─── Component ───────────────────────────────────────────

interface QuickActionsBarProps {
  onActionComplete: () => void
}

export default function QuickActionsBar({ onActionComplete }: QuickActionsBarProps) {
  const addToast = useToastStore((s) => s.addToast)

  const [loading, setLoading] = useState<Record<string, boolean>>({})
  const [customActions, setCustomActions] = useLocalStorage<CustomAction[]>('quick_actions_custom', [])
  const [showCreateForm, setShowCreateForm] = useState(false)
  const [previewData, setPreviewData] = useState<QuickActionPlan | null>(null)
  const [previewTitle, setPreviewTitle] = useState('')
  const [executing, setExecuting] = useState(false)

  const [formName, setFormName] = useState('')
  const [formIcon, setFormIcon] = useState('⚡')
  const [formPrompt, setFormPrompt] = useState('')
  const [formActionType, setFormActionType] = useState<string>('label')

  const handleAction = async (actionId: string, apiCallFn: () => Promise<QuickActionPlan>, actionName: string) => {
    setLoading((prev) => ({ ...prev, [actionId]: true }))
    try {
      const plan = await apiCallFn()
      setPreviewData(plan)
      setPreviewTitle(actionName)
    } catch (e) {
      addToast(`Error en ${actionName}: ${(e as Error).message}`, 'error')
    }
    setLoading((prev) => ({ ...prev, [actionId]: false }))
  }

  const handleCustomAction = async (action: CustomAction) => {
    setLoading((prev) => ({ ...prev, [action.id]: true }))
    try {
      const plan = await api.quickActionCustom(action.prompt, action.actionType)
      setPreviewData(plan)
      setPreviewTitle(action.name)
    } catch (e) {
      addToast(`Error en ${action.name}: ${(e as Error).message}`, 'error')
    }
    setLoading((prev) => ({ ...prev, [action.id]: false }))
  }

  const handleConfirm = async (excludedIds: string[]) => {
    setExecuting(true)
    try {
      const result = await api.quickActionExecute(previewData!, excludedIds)
      const msg = `✅ ${result.succeeded} procesados, ${result.failed} fallidos, ${result.skipped} omitidos`
      addToast(msg, result.failed > 0 ? 'error' : 'success')
      setPreviewData(null)
      onActionComplete()
    } catch (e) {
      addToast(`Error ejecutando: ${(e as Error).message}`, 'error')
    }
    setExecuting(false)
  }

  const handleCreateAction = () => {
    const { valid, errors } = validateCustomAction({ name: formName, prompt: formPrompt, actionType: formActionType })
    if (!valid) { addToast(errors[0]!, 'error'); return }
    const newAction: CustomAction = {
      id: crypto.randomUUID ? crypto.randomUUID() : `custom-${Date.now()}`,
      name: formName.trim(), icon: formIcon || '⚡', prompt: formPrompt,
      actionType: formActionType as ActionType, createdAt: new Date().toISOString(),
    }
    setCustomActions((prev) => [...prev, newAction])
    setFormName(''); setFormIcon('⚡'); setFormPrompt(''); setFormActionType('label')
    setShowCreateForm(false)
    addToast(`Acción "${newAction.name}" creada`, 'success')
  }

  const handleDeleteAction = (id: string) => {
    setCustomActions((prev) => prev.filter((a) => a.id !== id))
    addToast('Acción eliminada', 'success')
  }

  return (
    <>
      <div className="quick-actions-bar">
        {PREDEFINED_ACTIONS.map((action) => (
          <div key={action.id} className="quick-action-wrapper">
            <button className={`btn quick-action-btn${loading[action.id] ? ' loading' : ''}`}
              onClick={() => handleAction(action.id, action.apiCall, action.name)}
              disabled={loading[action.id]} data-tooltip={action.description} aria-label={action.name}>
              {loading[action.id] ? <span className="quick-action-spinner" /> : <span className="quick-action-icon">{action.icon}</span>}
              <span>{action.name}</span>
            </button>
          </div>
        ))}

        {customActions.map((action) => (
          <div key={action.id} className="quick-action-wrapper">
            <button className={`btn quick-action-btn custom${loading[action.id] ? ' loading' : ''}`}
              onClick={() => handleCustomAction(action)} disabled={loading[action.id]}
              data-tooltip={action.prompt} aria-label={action.name}>
              {loading[action.id] ? <span className="quick-action-spinner" /> : <span className="quick-action-icon">{action.icon}</span>}
              <span>{action.name}</span>
            </button>
            <button className="quick-action-delete" onClick={() => handleDeleteAction(action.id)}
              title="Eliminar acción" aria-label={`Eliminar ${action.name}`}>✕</button>
          </div>
        ))}

        <button className="btn quick-action-btn add" onClick={() => setShowCreateForm(!showCreateForm)}
          data-tooltip="Crear acción personalizada" aria-label="Crear acción personalizada">
          <span className="quick-action-icon">➕</span>
        </button>
      </div>

      {showCreateForm && (
        <div className="quick-action-form">
          <div className="quick-action-form-header">
            <strong>Nueva acción personalizada</strong>
            <button className="btn ghost sm" onClick={() => setShowCreateForm(false)}>✕</button>
          </div>
          <div className="quick-action-form-fields">
            <div className="form-row"><label htmlFor="qa-icon">Icono</label>
              <input id="qa-icon" type="text" value={formIcon} onChange={(e) => setFormIcon(e.target.value)} maxLength={2} className="form-input icon-input" placeholder="⚡" /></div>
            <div className="form-row"><label htmlFor="qa-name">Nombre</label>
              <input id="qa-name" type="text" value={formName} onChange={(e) => setFormName(e.target.value)} maxLength={50} className="form-input" placeholder="Ej: Compras Amazon" /></div>
            <div className="form-row"><label htmlFor="qa-prompt">Prompt de IA</label>
              <textarea id="qa-prompt" value={formPrompt} onChange={(e) => setFormPrompt(e.target.value)} className="form-input" rows={3} placeholder="Ej: Encuentra correos de Amazon y etiquétalos como Compras" /></div>
            <div className="form-row"><label htmlFor="qa-type">Tipo de acción</label>
              <select id="qa-type" value={formActionType} onChange={(e) => setFormActionType(e.target.value)} className="form-input">
                <option value="label">🏷️ Etiquetar</option><option value="archive">📦 Archivar</option>
                <option value="delete">🗑️ Eliminar</option><option value="classify">📊 Clasificar</option>
              </select></div>
          </div>
          <div className="quick-action-form-actions">
            <button className="btn" onClick={() => setShowCreateForm(false)}>Cancelar</button>
            <button className="btn primary" onClick={handleCreateAction}>Guardar</button>
          </div>
        </div>
      )}

      <ActionPreviewDialog open={!!previewData} title={previewTitle} plan={previewData}
        onConfirm={handleConfirm} onCancel={() => { setPreviewData(null); setPreviewTitle('') }} loading={executing} />
    </>
  )
}

export { VALID_ACTION_TYPES }
