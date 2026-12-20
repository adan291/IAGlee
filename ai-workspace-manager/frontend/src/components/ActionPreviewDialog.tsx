import { useState, useMemo } from 'react'
import ConfirmDialog from './ConfirmDialog'
import type { QuickActionPlan, QuickActionItem } from '../types'

interface ActionPreviewDialogProps {
  open: boolean
  title: string
  plan: QuickActionPlan | null
  onConfirm: (excludedIds: string[]) => void
  onCancel: () => void
  loading: boolean
}

const ACTION_LABELS: Record<string, { label: string; icon: string; className: string }> = {
  archive: { label: 'Archivar', icon: '📦', className: 'archive' },
  delete: { label: 'Eliminar', icon: '🗑️', className: 'delete' },
  label: { label: 'Etiquetar', icon: '🏷️', className: 'label' },
  keep: { label: 'Mantener', icon: '✅', className: 'keep' },
}

const GROUP_ORDER = ['archive', 'delete', 'label', 'keep'] as const

export default function ActionPreviewDialog({ open, title, plan, onConfirm, onCancel, loading }: ActionPreviewDialogProps) {
  const [excludedIds, setExcludedIds] = useState<Set<string>>(new Set())
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false)

  const grouped = useMemo(() => {
    if (!plan?.items) return {} as Record<string, QuickActionItem[]>
    const groups: Record<string, QuickActionItem[]> = {}
    for (const item of plan.items) {
      const action = item.action || 'keep'
      if (!groups[action]) groups[action] = []
      groups[action]!.push(item)
    }
    return groups
  }, [plan])

  const counters = useMemo(() => {
    if (!plan?.items) return { total: 0, archive: 0, delete: 0, label: 0, keep: 0 }
    const c = { total: 0, archive: 0, delete: 0, label: 0, keep: 0 }
    for (const item of plan.items) {
      if (excludedIds.has(item.id)) continue
      c.total++
      const action = item.action || 'keep'
      if (action in c) {
        const key = action as keyof typeof c
        c[key]++
      }
    }
    return c
  }, [plan, excludedIds])

  if (!open || !plan) return null

  const toggleExclude = (id: string) => {
    setExcludedIds((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const handleConfirm = () => {
    const pendingDeletes = (grouped.delete || []).filter((i) => !excludedIds.has(i.id))
    if (pendingDeletes.length > 0 && !showDeleteConfirm) {
      setShowDeleteConfirm(true)
      return
    }
    onConfirm(Array.from(excludedIds))
  }

  const deleteItems = (grouped.delete || [])
    .filter((i) => !excludedIds.has(i.id))
    .map((i) => ({ id: i.id, name: i.subject || i.from, reason: i.reason }))

  return (
    <>
      <div className="confirm-overlay" role="dialog" aria-modal="true" aria-label={title} onClick={onCancel}>
        <div className="action-preview-dialog" onClick={(e) => e.stopPropagation()}>
          <div className="action-preview-header">
            <h2 className="confirm-title">{title}</h2>
            {loading && <span className="action-preview-loading-badge">Ejecutando…</span>}
          </div>

          <div className="action-preview-summary">
            <span className="summary-counter">📊 Total: <strong>{counters.total}</strong></span>
            {counters.archive > 0 && <span className="summary-counter archive">📦 Archivar: <strong>{counters.archive}</strong></span>}
            {counters.delete > 0 && <span className="summary-counter delete">🗑️ Eliminar: <strong>{counters.delete}</strong></span>}
            {counters.label > 0 && <span className="summary-counter label">🏷️ Etiquetar: <strong>{counters.label}</strong></span>}
          </div>

          {loading && (
            <div className="action-preview-progress"><div className="spinner" /><span>Procesando correos…</span></div>
          )}

          <div className="action-preview-groups">
            {GROUP_ORDER.map((action) => {
              const items = grouped[action]
              if (!items || items.length === 0) return null
              const meta = ACTION_LABELS[action] || ACTION_LABELS.keep!

              return (
                <div key={action} className="action-group">
                  <div className="action-group-header">
                    <span className={`action-badge ${meta.className}`}>{meta.icon} {meta.label}</span>
                    <span className="action-group-count">{items.length}</span>
                  </div>
                  <ul className="action-group-list" role="list">
                    {items.map((item) => (
                      <li key={item.id} className={`action-group-item${excludedIds.has(item.id) ? ' excluded' : ''}`}>
                        <label className="action-exclude-checkbox">
                          <input type="checkbox" checked={!excludedIds.has(item.id)}
                            onChange={() => toggleExclude(item.id)} disabled={loading} />
                        </label>
                        <div className="action-item-info">
                          <span className="action-item-subject">{item.subject}</span>
                          <span className="action-item-from">{item.from}</span>
                        </div>
                        <div className="action-item-meta">
                          {item.label && <span className="action-badge label">{item.label}</span>}
                          <span className="action-item-reason">{item.reason}</span>
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              )
            })}
          </div>

          <div className="confirm-actions">
            <button className="btn" onClick={onCancel} type="button" disabled={loading}>Cancelar</button>
            <button className="btn primary" onClick={handleConfirm} type="button" disabled={loading || counters.total === 0}>
              {loading ? 'Ejecutando…' : 'Confirmar'}
            </button>
          </div>
        </div>
      </div>

      <ConfirmDialog open={showDeleteConfirm} title="Confirmar eliminación de correos"
        itemCount={deleteItems.length} items={deleteItems}
        onConfirm={() => { setShowDeleteConfirm(false); onConfirm(Array.from(excludedIds)) }}
        onCancel={() => setShowDeleteConfirm(false)} />
    </>
  )
}
