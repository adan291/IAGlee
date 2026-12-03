import { useDialog } from '../hooks/useDialog'
import type { ConfirmItem } from '../types'

interface ConfirmDialogProps {
  open: boolean
  title: string
  itemCount: number
  items: ConfirmItem[]
  onConfirm: () => void
  onCancel: () => void
}

export default function ConfirmDialog({
  open,
  title,
  itemCount,
  items,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const ref = useDialog<HTMLDivElement>(open, onCancel)

  if (!open) return null

  return (
    <div
      className="confirm-overlay"
      role="dialog"
      aria-modal="true"
      aria-label={title}
      onClick={onCancel}
    >
      <div ref={ref} className="confirm-dialog" onClick={(e) => e.stopPropagation()}>
        <div className="confirm-header">
          <span className="confirm-icon" aria-hidden="true">⚠️</span>
          <h2 className="confirm-title">{title}</h2>
        </div>

        <p className="confirm-count" data-testid="confirm-count">
          Se eliminarán <strong>{itemCount}</strong> elemento{itemCount !== 1 ? 's' : ''}
        </p>

        {items && items.length > 0 && (
          <ul className="confirm-items" role="list">
            {items.map((item) => (
              <li key={item.id} className="confirm-item">
                <span className="confirm-item-name">{item.name}</span>
                <span className="confirm-item-reason badge spam">{item.reason}</span>
              </li>
            ))}
          </ul>
        )}

        <div className="confirm-actions">
          {/* El foco inicial va a Cancelar: Enter por inercia no debe borrar nada */}
          <button className="btn" onClick={onCancel} type="button" data-autofocus>
            Cancelar
          </button>
          <button className="btn danger" onClick={onConfirm} type="button">
            Confirmar
          </button>
        </div>
      </div>
    </div>
  )
}
