import { useState, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api, ApiError } from '../api'
import { useToastStore } from '../stores/useToastStore'
import { useStatsStore } from '../stores/useStatsStore'
import ConfirmDialog from './ConfirmDialog'
import EmailDetailPanel from './EmailDetailPanel'
import QuickActionsBar from './QuickActionsBar'
import ProviderBadge from './ProviderBadge'
import type { Email, EmailClassification, GmailLabel, ConfirmItem, Connection } from '../types'
import type { ProviderFilterValue } from '../stores/useProviderFilterStore'

// ─── Constants ───────────────────────────────────────────

const SYSTEM_LABELS = ['INBOX', 'STARRED', 'IMPORTANT', 'SENT', 'DRAFT', 'SPAM', 'TRASH']
const CATEGORY_LABELS = [
  'CATEGORY_PRIMARY', 'CATEGORY_SOCIAL', 'CATEGORY_PROMOTIONS',
  'CATEGORY_UPDATES', 'CATEGORY_FORUMS',
]
const LABEL_ICONS: Record<string, string> = {
  INBOX: '📥', STARRED: '⭐', IMPORTANT: '🔴', SENT: '📤', DRAFT: '📝',
  SPAM: '⚠️', TRASH: '🗑️', CATEGORY_PRIMARY: '📌', CATEGORY_SOCIAL: '👥',
  CATEGORY_PROMOTIONS: '🏷️', CATEGORY_UPDATES: '🔔', CATEGORY_FORUMS: '💬',
}
const LABEL_NAMES: Record<string, string> = {
  INBOX: 'Recibidos', STARRED: 'Destacados', IMPORTANT: 'Importantes',
  SENT: 'Enviados', DRAFT: 'Borradores', SPAM: 'Spam', TRASH: 'Papelera',
  CATEGORY_PRIMARY: 'Principal', CATEGORY_SOCIAL: 'Social',
  CATEGORY_PROMOTIONS: 'Promociones', CATEGORY_UPDATES: 'Notificaciones',
  CATEGORY_FORUMS: 'Foros',
}

const PROVIDER_CONFIG = {
  google: { name: 'Gmail', loginUrl: '/auth/login' },
  microsoft: { name: 'Outlook', loginUrl: '/auth/microsoft/login' },
} as const

// ─── Props ───────────────────────────────────────────────

interface GmailPanelProps {
  provider?: 'google' | 'microsoft'
}

// ─── Component ───────────────────────────────────────────

export default function GmailPanel({ provider }: GmailPanelProps) {
  const addToast = useToastStore((s) => s.addToast)
  const updateStats = useStatsStore((s) => s.updateStats)
  const queryClient = useQueryClient()

  // The effective provider filter to pass to API calls
  const effectiveProvider: ProviderFilterValue = provider || 'all'

  const [search, setSearch] = useState('')
  const [activeQuery, setActiveQuery] = useState('')
  const [activeLabel, setActiveLabel] = useState<string | null>(null)
  const [filter, setFilter] = useState('all')
  const [pageToken, setPageToken] = useState('')
  const [pageHistory, setPageHistory] = useState<string[]>([])
  const [selectedEmailId, setSelectedEmailId] = useState<string | null>(null)
  const [classified, setClassified] = useState<Record<string, EmailClassification>>({})
  const [classifying, setClassifying] = useState<Record<string, boolean>>({})
  const [deletingEmail, setDeletingEmail] = useState<Record<string, boolean>>({})
  const [organizeResult, setOrganizeResult] = useState<{ processed?: number; results?: Array<{ subject?: string; id?: string; action_taken?: string }> } | null>(null)
  const [confirmDialog, setConfirmDialog] = useState<{
    open: boolean; title: string; itemCount: number; items: ConfirmItem[]; pendingAction: (() => void) | null
  }>({ open: false, title: '', itemCount: 0, items: [], pendingAction: null })

  // ─── Connection Check ────────────────────────────────

  const connectionsQuery = useQuery({
    queryKey: ['connections'],
    queryFn: () => api.getConnections(),
    staleTime: 30_000,
  })

  const isProviderConnected = (() => {
    if (!provider) return true // No provider prop = legacy mode, assume connected
    if (!connectionsQuery.data) return false
    return connectionsQuery.data.some((c: Connection) => c.id === provider && c.connected)
  })()

  // ─── Queries ─────────────────────────────────────────

  const emailsQuery = useQuery({
    queryKey: ['emails', activeQuery, pageToken, effectiveProvider],
    queryFn: async () => {
      try {
        const data = await api.getEmails(activeQuery, 20, pageToken, effectiveProvider)
        const emailList = Array.isArray(data) ? data : (data as { emails: Email[]; nextPageToken?: string }).emails || []
        const npt = Array.isArray(data) ? null : (data as { nextPageToken?: string }).nextPageToken || null
        return { emails: emailList as Email[], nextPageToken: npt }
      } catch (e) {
        if (e instanceof ApiError && e.code === 'PROVIDER_NOT_CONNECTED') {
          addToast('El proveedor seleccionado no está conectado. Conéctalo desde el panel de conexiones.', 'error')
        }
        throw e
      }
    },
    enabled: isProviderConnected,
    placeholderData: (prev) => prev,
  })

  const labelsQuery = useQuery({
    queryKey: ['gmail-labels'],
    queryFn: () => api.getLabels(),
    staleTime: 60_000,
    enabled: isProviderConnected && provider !== 'microsoft',
  })

  // Auto-classify when emails load
  useEffect(() => {
    if (!emailsQuery.data?.emails.length) return
    api.classifyAllLocal(emailsQuery.data.emails.length)
      .then((cls) => setClassified((prev) => ({ ...prev, ...cls })))
      .catch(() => {})
  }, [emailsQuery.data?.emails])

  // Update stats
  useEffect(() => {
    if (emailsQuery.data?.emails.length) {
      updateStats({ emails: emailsQuery.data.emails.length })
    }
  }, [emailsQuery.data, updateStats])

  useEffect(() => {
    if (labelsQuery.data) {
      const inbox = labelsQuery.data.find((l: GmailLabel) => l.id === 'INBOX')
      if (inbox) updateStats({ emails: inbox.total })
    }
  }, [labelsQuery.data, updateStats])

  // ─── Mutations ───────────────────────────────────────

  const organizeMutation = useMutation({
    mutationFn: () => api.autoOrganizeGmail(10),
    onMutate: () => addToast('Organizando correos...', 'info'),
    onSuccess: (result) => {
      setOrganizeResult(result)
      addToast(`Organizados ${result?.processed || 0} correos`, 'success')
      queryClient.invalidateQueries({ queryKey: ['emails'] })
    },
    onError: (e: Error) => addToast(`Error organizando: ${e.message}`, 'error'),
  })

  const cleanSpamMutation = useMutation({
    mutationFn: (confirmed: boolean) => api.runEmailAgent('clean_spam', { confirmed }),
    onMutate: () => addToast('Buscando spam...', 'info'),
    onSuccess: (data, confirmed) => {
      if (data?.requires_confirmation && !confirmed) {
        const preview = data.preview || { count: 0, items: [] }
        setConfirmDialog({
          open: true,
          title: 'Eliminar correos spam',
          itemCount: preview.count || 0,
          items: (preview.items || []).map((item) => ({
            id: item.id,
            name: item.name || item.subject || item.id,
            reason: item.reason || 'spam',
          })),
          pendingAction: () => cleanSpamMutation.mutate(true),
        })
        return
      }
      addToast(`${data?.deleted || 0} correos spam eliminados`, 'success')
      queryClient.invalidateQueries({ queryKey: ['emails'] })
    },
    onError: (e: Error) => addToast(`Error limpiando spam: ${e.message}`, 'error'),
  })

  // ─── Handlers ────────────────────────────────────────

  const handleSearch = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      setPageHistory([])
      setPageToken('')
      setActiveQuery(search)
      setActiveLabel(null)
    }
  }

  const selectLabel = (label: GmailLabel) => {
    const query = `label:${label.name}`
    setActiveLabel(label.id)
    setSearch(query)
    setActiveQuery(query)
    setFilter('all')
    setPageHistory([])
    setPageToken('')
  }

  const goToInbox = () => {
    setActiveLabel(null)
    setSearch('')
    setActiveQuery('')
    setFilter('all')
    setPageHistory([])
    setPageToken('')
  }

  const goNextPage = () => {
    const npt = emailsQuery.data?.nextPageToken
    if (!npt) return
    setPageHistory((prev) => [...prev, pageToken])
    setPageToken(npt)
  }

  const goPrevPage = () => {
    if (pageHistory.length === 0) return
    const prev = [...pageHistory]
    const token = prev.pop() || ''
    setPageHistory(prev)
    setPageToken(token)
  }

  const classifyOneWithAI = async (msgId: string) => {
    setClassifying((prev) => ({ ...prev, [msgId]: true }))
    try {
      const result = await api.classifyEmail(msgId)
      setClassified((prev) => ({ ...prev, [msgId]: result.classification }))
    } catch (e) {
      addToast(`Error clasificando con IA: ${(e as Error).message}`, 'error')
    }
    setClassifying((prev) => ({ ...prev, [msgId]: false }))
  }

  const deleteEmail = async (email: Email, confirmed = false) => {
    setDeletingEmail((prev) => ({ ...prev, [email.id]: true }))
    try {
      const data = await api.runEmailAgent('delete', { confirmed, message_id: email.id })
      if (data?.requires_confirmation && !confirmed) {
        const preview = data.preview || { count: 1, items: [] }
        setConfirmDialog({
          open: true,
          title: 'Eliminar correo',
          itemCount: preview.count || 1,
          items: (preview.items || [{ id: email.id, name: email.subject || '(sin asunto)', reason: 'eliminación manual' }])
            .map((item) => ({ id: item.id, name: item.name || item.subject || item.id, reason: item.reason || 'eliminación manual' })),
          pendingAction: () => deleteEmail(email, true),
        })
        setDeletingEmail((prev) => ({ ...prev, [email.id]: false }))
        return
      }
      addToast('Correo eliminado', 'success')
      queryClient.invalidateQueries({ queryKey: ['emails'] })
    } catch (e) {
      addToast(`Error eliminando correo: ${(e as Error).message}`, 'error')
    }
    setDeletingEmail((prev) => ({ ...prev, [email.id]: false }))
  }

  const handleConfirm = () => {
    const { pendingAction } = confirmDialog
    setConfirmDialog((prev) => ({ ...prev, open: false }))
    if (pendingAction) pendingAction()
  }

  // ─── Not Connected State ─────────────────────────────

  if (provider && connectionsQuery.isLoading) {
    return <div className="loading"><div className="spinner" />Verificando conexión...</div>
  }

  if (provider && !isProviderConnected) {
    const config = PROVIDER_CONFIG[provider]
    return (
      <div style={{ textAlign: 'center', padding: '2rem' }}>
        <p>No estás conectado a {config.name}</p>
        <a href={config.loginUrl} className="btn primary">Conectar con {config.name}</a>
      </div>
    )
  }

  // ─── Derived State ───────────────────────────────────

  const emails = emailsQuery.data?.emails || []
  const categories = [...new Set(Object.values(classified).map((c) => c.category).filter(Boolean))]
  const filteredEmails = filter === 'all' ? emails : emails.filter((e) => classified[e.id]?.category === filter)

  const labels = labelsQuery.data || []
  const mainLabels = labels.filter((l: GmailLabel) => SYSTEM_LABELS.includes(l.id))
  const catLabels = labels.filter((l: GmailLabel) => CATEGORY_LABELS.includes(l.id))
  const userLabels = labels.filter((l: GmailLabel) => l.type === 'user' && l.total > 0)

  const showSidebar = provider !== 'microsoft'

  // ─── Render ──────────────────────────────────────────

  return (
    <div className={`gmail-layout${selectedEmailId ? ' with-detail-panel' : ''}`}>
      {/* Sidebar - only for Google (labels are Gmail-specific) */}
      {showSidebar && (
        <aside className="gmail-sidebar">
          <div className="sidebar-section">
            {mainLabels.map((label: GmailLabel) => (
              <button key={label.id} className={`sidebar-item ${activeLabel === label.id ? 'active' : ''}`} onClick={() => selectLabel(label)}>
                <span className="sidebar-icon">{LABEL_ICONS[label.id] || '📁'}</span>
                <span className="sidebar-name">{LABEL_NAMES[label.id] || label.name}</span>
                {label.unread > 0 && <span className="sidebar-count">{label.unread.toLocaleString()}</span>}
              </button>
            ))}
          </div>
          <div className="sidebar-divider" />
          <div className="sidebar-label">Categorías</div>
          <div className="sidebar-section">
            {catLabels.map((label: GmailLabel) => (
              <button key={label.id} className={`sidebar-item ${activeLabel === label.id ? 'active' : ''}`} onClick={() => selectLabel(label)}>
                <span className="sidebar-icon">{LABEL_ICONS[label.id] || '📁'}</span>
                <span className="sidebar-name">{LABEL_NAMES[label.id] || label.name}</span>
                {label.total > 0 && <span className="sidebar-count dim">{label.total.toLocaleString()}</span>}
              </button>
            ))}
          </div>
          {userLabels.length > 0 && (
            <>
              <div className="sidebar-divider" />
              <div className="sidebar-label">Etiquetas</div>
              <div className="sidebar-section">
                {userLabels.map((label: GmailLabel) => (
                  <button key={label.id} className={`sidebar-item ${activeLabel === label.id ? 'active' : ''}`} onClick={() => selectLabel(label)}>
                    <span className="sidebar-icon">🏷️</span>
                    <span className="sidebar-name">{label.name}</span>
                    {label.total > 0 && <span className="sidebar-count dim">{label.total.toLocaleString()}</span>}
                  </button>
                ))}
              </div>
            </>
          )}
        </aside>
      )}

      {/* Main Content */}
      <div className="gmail-main">
        <div className="gmail-toolbar">
          <div className="toolbar-left">
            {activeLabel && (
              <button className="btn sm ghost" onClick={goToInbox} title="Volver a Recibidos">← Inbox</button>
            )}
            <input type="text" placeholder="Buscar correos..." value={search}
              onChange={(e) => setSearch(e.target.value)} onKeyDown={handleSearch}
              className="gmail-search" aria-label="Buscar correos" />
          </div>
          <div className="toolbar-right">
            <button className="btn sm" onClick={() => queryClient.invalidateQueries({ queryKey: ['emails'] })} disabled={emailsQuery.isFetching}>
              {emailsQuery.isFetching ? '⏳' : '🔄'}
            </button>
            {provider !== 'microsoft' && (
              <button className="btn sm primary" onClick={() => organizeMutation.mutate()} disabled={organizeMutation.isPending}>
                {organizeMutation.isPending ? '⏳' : '🧠'} Organizar
              </button>
            )}
            {provider !== 'microsoft' && (
              <button className="btn sm danger" onClick={() => cleanSpamMutation.mutate(false)} disabled={cleanSpamMutation.isPending}>
                {cleanSpamMutation.isPending ? '⏳' : '⚠️'} Spam
              </button>
            )}
          </div>
        </div>

        <QuickActionsBar onActionComplete={() => queryClient.invalidateQueries({ queryKey: ['emails'] })} />

        {categories.length > 0 && (
          <div className="filter-bar">
            <button className={`filter-btn ${filter === 'all' ? 'active' : ''}`} onClick={() => setFilter('all')}>
              Todos ({emails.length})
            </button>
            {categories.map((cat) => (
              <button key={cat} className={`filter-btn ${filter === cat ? 'active' : ''} ${cat}`} onClick={() => setFilter(cat)}>
                {cat} ({emails.filter((e) => classified[e.id]?.category === cat).length})
              </button>
            ))}
          </div>
        )}

        {organizeResult && (
          <div className="result-panel">
            <div className="result-header">
              <strong>✅ Organizados: {organizeResult.processed} correos</strong>
              <button className="btn ghost sm" onClick={() => setOrganizeResult(null)}>✕</button>
            </div>
            <div className="result-body">
              <div className="result-steps">
                {(organizeResult.results || []).slice(0, 8).map((r, i) => (
                  <div key={i} className="result-step">
                    <span className="step-icon">{r.action_taken && r.action_taken !== 'sin cambios' ? '✅' : '➖'}</span>
                    <span className="step-target">{r.subject?.slice(0, 50) || r.id}</span>
                    <span className="step-result">{r.action_taken || 'sin cambios'}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Email list */}
        {emailsQuery.isLoading ? (
          <div className="loading"><div className="spinner" />Cargando correos...</div>
        ) : emails.length === 0 ? (
          <div className="empty">No hay correos{search ? ` para "${search}"` : ''}</div>
        ) : filteredEmails.length === 0 ? (
          <div className="empty">No hay correos en &quot;{filter}&quot;</div>
        ) : (
          <div className="email-list">
            {filteredEmails.map((email) => {
              const cls = classified[email.id]
              const isClassifying = classifying[email.id]
              return (
                <div key={email.id} className="email-row" onClick={() => setSelectedEmailId(email.id)}
                  role="button" tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && setSelectedEmailId(email.id)}>
                  <ProviderBadge provider={email.provider} />
                  <div className="email-from">{email.from?.split('<')[0]?.trim() || email.from}</div>
                  <div className="email-content">
                    <span className="email-subject">{email.subject || '(sin asunto)'}</span>
                    <span className="email-snippet">{email.snippet?.slice(0, 80)}</span>
                  </div>
                  <div className="email-meta">
                    {cls ? (
                      <div className="email-tags">
                        <span className={`badge ${cls.category}`}>{cls.category}</span>
                        {cls.tags?.includes('destacado') && <span className="tag destacado">⭐</span>}
                        {cls.tags?.includes('importante') && <span className="tag importante">🔴</span>}
                        {cls.tags?.includes('no leído') && <span className="tag unread">●</span>}
                      </div>
                    ) : isClassifying ? <span className="email-loading">⏳</span> : null}
                    <span className="email-date">{email.date?.split(',')[0] || email.date}</span>
                  </div>
                  <div className="email-actions" onClick={(e) => e.stopPropagation()}>
                    {!cls && !isClassifying && (
                      <button className="btn sm" onClick={() => classifyOneWithAI(email.id)} title="Clasificar con IA">🧠</button>
                    )}
                    <button className="btn sm danger" disabled={deletingEmail[email.id]} onClick={() => deleteEmail(email)} title="Eliminar">
                      {deletingEmail[email.id] ? '⏳' : '🗑️'}
                    </button>
                  </div>
                </div>
              )
            })}
          </div>
        )}

        <div className="gmail-pagination">
          <button className="btn sm" onClick={goPrevPage} disabled={pageHistory.length === 0 || emailsQuery.isFetching}>← Anterior</button>
          <span className="pagination-info">Página {pageHistory.length + 1} · {emails.length} correos</span>
          <button className="btn sm" onClick={goNextPage} disabled={!emailsQuery.data?.nextPageToken || emailsQuery.isFetching}>Siguiente →</button>
        </div>
      </div>

      {selectedEmailId !== null && (
        <EmailDetailPanel emailId={selectedEmailId} emails={filteredEmails} classifications={classified}
          onClose={() => setSelectedEmailId(null)} onNavigate={(id: string) => setSelectedEmailId(id)}
          onEmailAction={() => queryClient.invalidateQueries({ queryKey: ['emails'] })} />
      )}

      <ConfirmDialog open={confirmDialog.open} title={confirmDialog.title}
        itemCount={confirmDialog.itemCount} items={confirmDialog.items}
        onConfirm={handleConfirm} onCancel={() => setConfirmDialog((prev) => ({ ...prev, open: false }))} />
    </div>
  )
}
