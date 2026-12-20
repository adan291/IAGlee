import { useMemo, useState, useEffect } from 'react'
import { useDialog } from '../hooks/useDialog'
import type { OrganizePlan, OrganizePlanItem } from '../types'

interface OrganizePreviewDialogProps {
  open: boolean
  plan: OrganizePlan | null
  loading: boolean
  executing: boolean
  onlyMedia: boolean
  onOnlyMediaChange: (value: boolean) => void
  onConfirm: (excludedIds: string[]) => void
  onCancel: () => void
}

/** Vista previa del plan de organización: agrupado por carpeta destino, con exclusiones. */
export default function OrganizePreviewDialog({
  open, plan, loading, executing, onlyMedia, onOnlyMediaChange, onConfirm, onCancel,
}: OrganizePreviewDialogProps) {
  const ref = useDialog<HTMLDivElement>(open, () => { if (!executing) onCancel() })
  const [excluded, setExcluded] = useState<Set<string>>(new Set())

  // Un plan nuevo empieza sin exclusiones
  useEffect(() => { setExcluded(new Set()) }, [plan])

  const groups = useMemo(() => {
    const map = new Map<string, OrganizePlanItem[]>()
    for (const item of plan?.items ?? []) {
      const list = map.get(item.target_folder) ?? []
      list.push(item)
      map.set(item.target_folder, list)
    }
    return [...map.entries()].sort(([a], [b]) => a.localeCompare(b))
  }, [plan])

  const total = plan?.items.length ?? 0
  const selected = total - excluded.size
  const byUploadDate = useMemo(
    () => (plan?.items ?? []).filter((i) => i.date_source === 'subida' && i.mimeType.startsWith('image/')).length,
    [plan],
  )

  if (!open) return null

  const toggle = (ids: string[], include: boolean) => {
    setExcluded((prev) => {
      const next = new Set(prev)
      for (const id of ids) {
        if (include) next.delete(id)
        else next.add(id)
      }
      return next
    })
  }

  return (
    <div className="confirm-overlay" onClick={() => !executing && onCancel()}>
      <div
        ref={ref}
        className="confirm-dialog organize-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="organize-title"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="confirm-header">
          <h2 id="organize-title" className="confirm-title">Organizar por tipo y fecha</h2>
        </div>

        <label className="organize-toggle">
          <input
            type="checkbox"
            checked={onlyMedia}
            onChange={(e) => onOnlyMediaChange(e.target.checked)}
            disabled={loading || executing}
          />
          Solo fotos, vídeos y audio
        </label>

        {loading ? (
          <div className="loading" role="status"><div className="spinner" />Calculando plan...</div>
        ) : total === 0 ? (
          <p className="organize-empty">No hay nada que mover en esta carpeta.</p>
        ) : (
          <>
            <p className="confirm-count" role="status">
              Se moverán <strong className="organize-count">{selected}</strong> de {total} archivos
              a {groups.length} carpeta{groups.length !== 1 ? 's' : ''}.
            </p>
            {byUploadDate > 0 && (
              <p className="organize-note">
                {byUploadDate} foto{byUploadDate !== 1 ? 's' : ''} no tiene{byUploadDate !== 1 ? 'n' : ''} fecha
                de captura: se usará la fecha de subida a Drive.
              </p>
            )}
            <div className="organize-groups">
              {groups.map(([folder, items]) => {
                const ids = items.map((i) => i.id)
                const groupSelected = ids.filter((id) => !excluded.has(id)).length
                return (
                  <details key={folder} className="organize-group">
                    <summary>
                      <input
                        type="checkbox"
                        aria-label={`Incluir carpeta ${folder}`}
                        checked={groupSelected === ids.length}
                        ref={(el) => { if (el) el.indeterminate = groupSelected > 0 && groupSelected < ids.length }}
                        onClick={(e) => e.stopPropagation()}
                        onChange={(e) => toggle(ids, e.target.checked)}
                        disabled={executing}
                      />
                      <span className="organize-folder">{folder}</span>
                      <span className="organize-group-count">{groupSelected}/{ids.length}</span>
                    </summary>
                    <ul className="confirm-items">
                      {items.map((item) => (
                        <li key={item.id} className="confirm-item">
                          <label className="organize-item">
                            <input
                              type="checkbox"
                              checked={!excluded.has(item.id)}
                              onChange={(e) => toggle([item.id], e.target.checked)}
                              disabled={executing}
                            />
                            <span className="confirm-item-name">{item.name}</span>
                          </label>
                          {item.date_source && (
                            <span className={`badge ${item.date_source === 'captura' ? 'factura' : 'personal'}`}>
                              {item.date_source === 'captura' ? 'fecha de la foto' : 'fecha de subida'}
                            </span>
                          )}
                        </li>
                      ))}
                    </ul>
                  </details>
                )
              })}
            </div>
          </>
        )}

        <div className="confirm-actions">
          <button className="btn" type="button" onClick={onCancel} disabled={executing}>
            Cancelar
          </button>
          <button
            className="btn primary"
            type="button"
            data-autofocus
            onClick={() => onConfirm([...excluded])}
            disabled={loading || executing || selected === 0}
            aria-busy={executing}
          >
            {executing ? `Moviendo ${selected} archivos...` : `Mover ${selected} archivos`}
          </button>
        </div>
      </div>
    </div>
  )
}
