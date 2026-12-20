import { useState, useCallback, useMemo } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import DOMPurify from 'dompurify'
import { api } from '../api'
import { useToastStore } from '../stores/useToastStore'
import { useKeyboard } from '../hooks/useKeyboard'
import type { Email, EmailClassification, EmailDetail } from '../types'

const DOMPURIFY_CONFIG = {
  ALLOWED_TAGS: [
    'p', 'br', 'b', 'i', 'u', 'a', 'img', 'div', 'span',
    'table', 'tr', 'td', 'th', 'thead', 'tbody', 'ul', 'ol',
    'li', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'blockquote',
    'pre', 'code', 'strong', 'em', 'hr',
  ],
  ALLOWED_ATTR: ['href', 'src', 'alt', 'style', 'class', 'target', 'width', 'height'],
  ALLOW_DATA_ATTR: false,
  ADD_ATTR: ['target'],
  FORBID_TAGS: ['script', 'iframe', 'object', 'embed', 'form', 'input'],
}

interface EmailDetailPanelProps {
  emailId: string
  emails: Email[]
  classifications: Record<string, EmailClassification>
  onClose: () => void
  onNavigate: (id: string) => void
  onEmailAction: () => void
}

export default function EmailDetailPanel({
  emailId, emails, classifications, onClose, onNavigate, onEmailAction,
}: EmailDetailPanelProps) {
  const addToast = useToastStore((s) => s.addToast)
  const queryClient = useQueryClient()

  const [actionLoading, setActionLoading] = useState({ archive: false, delete: false, classify: false })

  const { data: emailData, isLoading, error, refetch } = useQuery({
    queryKey: ['email-detail', emailId],
    queryFn: () => api.getEmail(emailId),
    enabled: !!emailId,
  })

  // Keyboard navigation
  const keyMap = useMemo(() => ({
    Escape: () => onClose(),
    ArrowUp: () => {
      const index = emails.findIndex((e) => e.id === emailId)
      if (index > 0) onNavigate(emails[index - 1]!.id)
    },
    ArrowDown: () => {
      const index = emails.findIndex((e) => e.id === emailId)
      if (index >= 0 && index < emails.length - 1) onNavigate(emails[index + 1]!.id)
    },
  }), [emailId, emails, onClose, onNavigate])
  useKeyboard(keyMap)

  const handleArchive = async () => {
    setActionLoading((prev) => ({ ...prev, archive: true }))
    try {
      await api.runEmailAgent('archive', { message_id: emailId })
      addToast('Correo archivado', 'success')
    } catch (e) {
      addToast(`Error archivando correo: ${(e as Error).message}`, 'error')
    }
    setActionLoading((prev) => ({ ...prev, archive: false }))
  }

  const handleDelete = async () => {
    if (!window.confirm('¿Estás seguro de que deseas eliminar este correo?')) return
    setActionLoading((prev) => ({ ...prev, delete: true }))
    try {
      await api.runEmailAgent('delete', { confirmed: true, message_id: emailId })
      addToast('Correo eliminado', 'success')
      onClose()
      onEmailAction()
    } catch (e) {
      addToast(`Error eliminando correo: ${(e as Error).message}`, 'error')
    }
    setActionLoading((prev) => ({ ...prev, delete: false }))
  }

  const handleClassify = async () => {
    setActionLoading((prev) => ({ ...prev, classify: true }))
    try {
      await api.classifyEmail(emailId)
      onEmailAction()
      addToast('Correo clasificado con IA', 'success')
    } catch (e) {
      addToast(`Error clasificando correo: ${(e as Error).message}`, 'error')
    }
    setActionLoading((prev) => ({ ...prev, classify: false }))
  }

  const renderBody = () => {
    if (!emailData) return null
    const { body, body_html } = emailData as EmailDetail

    if (body_html) {
      const sanitized = DOMPurify.sanitize(body_html, DOMPURIFY_CONFIG)
      return <div className="email-body-html" dangerouslySetInnerHTML={{ __html: sanitized }} />
    }
    if (body) {
      return <pre className="email-body-text" style={{ whiteSpace: 'pre-wrap' }}>{body}</pre>
    }
    return <p className="email-body-empty">Este correo no tiene contenido textual</p>
  }

  return (
    <div className="email-detail-panel" data-testid="email-detail-panel">
      <button className="email-detail-back" data-testid="back-button" onClick={onClose}>← Volver</button>
      <button className="email-detail-close" onClick={onClose} aria-label="Cerrar panel" data-testid="close-button">✕</button>

      {isLoading && (
        <div className="loading" data-testid="loading-spinner"><div className="spinner" />Cargando correo...</div>
      )}

      {error && (
        <div className="email-detail-error" data-testid="error-message">
          <p>{(error as Error).message}</p>
          <button className="btn sm" onClick={() => refetch()}>Reintentar</button>
        </div>
      )}

      {!isLoading && !error && emailData && (
        <>
          <div className="email-detail-headers" data-testid="email-headers">
            <h2 className="email-detail-subject" data-testid="email-subject">
              {(emailData as EmailDetail).subject || '(sin asunto)'}
            </h2>
            <div className="email-detail-meta">
              <div data-testid="email-from"><strong>De:</strong> {(emailData as EmailDetail).from}</div>
              <div data-testid="email-to"><strong>Para:</strong> {(emailData as EmailDetail).to}</div>
              <div data-testid="email-date"><strong>Fecha:</strong> {(emailData as EmailDetail).date}</div>
            </div>
          </div>

          <div className="email-detail-classification" data-testid="email-classification">
            {classifications?.[emailId] ? (
              <div className="email-tags">
                <span className={`badge ${classifications[emailId]!.category}`} data-testid="classification-badge">
                  {classifications[emailId]!.category}
                </span>
                {classifications[emailId]!.tags?.includes('destacado') && <span className="tag destacado">⭐</span>}
                {classifications[emailId]!.tags?.includes('importante') && <span className="tag importante">🔴</span>}
              </div>
            ) : null}
          </div>

          <div className="email-detail-actions" data-testid="email-actions">
            <button className="btn sm" data-testid="action-archive" disabled={actionLoading.archive} onClick={handleArchive}>
              {actionLoading.archive ? '⏳' : '📦'} Archivar
            </button>
            <button className="btn sm danger" data-testid="action-delete" disabled={actionLoading.delete} onClick={handleDelete}>
              {actionLoading.delete ? '⏳' : '🗑️'} Eliminar
            </button>
            <button className="btn sm primary" data-testid="action-classify" disabled={actionLoading.classify} onClick={handleClassify}>
              {actionLoading.classify ? '⏳' : '🧠'} Clasificar con IA
            </button>
          </div>

          <div className="email-detail-body" data-testid="email-body">{renderBody()}</div>
        </>
      )}
    </div>
  )
}
