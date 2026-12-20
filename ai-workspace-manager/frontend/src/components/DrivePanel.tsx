import { useState, useMemo, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api, ApiError } from '../api'
import { useToastStore } from '../stores/useToastStore'
import { useStatsStore } from '../stores/useStatsStore'
import { useProviderFilterStore } from '../stores/useProviderFilterStore'
import ConfirmDialog from './ConfirmDialog'
import OrganizePreviewDialog from './OrganizePreviewDialog'
import ProviderBadge from './ProviderBadge'
import type { DriveFile, ConfirmItem, OrganizeResult } from '../types'

// ─── Helpers ─────────────────────────────────────────────

const TYPE_EMOJI: Record<string, string> = {
  folder: '📁', image: '🖼️', video: '🎬', pdf: '📕',
  spreadsheet: '📊', excel: '📊', presentation: '📽️', document: '📝', word: '📝',
}

function getEmoji(mimeType?: string): string {
  if (!mimeType) return '📄'
  for (const [key, emoji] of Object.entries(TYPE_EMOJI)) {
    if (mimeType.includes(key)) return emoji
  }
  return '📄'
}

function isFolder(file: DriveFile): boolean {
  return file.mimeType === 'application/vnd.google-apps.folder'
}

function formatSize(bytes?: string): string {
  if (!bytes) return '—'
  const n = parseInt(bytes)
  if (n > 1048576) return `${(n / 1048576).toFixed(1)} MB`
  if (n > 1024) return `${(n / 1024).toFixed(0)} KB`
  return `${n} B`
}

interface Breadcrumb {
  id: string
  name: string
}

// ─── Component ───────────────────────────────────────────

export default function DrivePanel() {
  const addToast = useToastStore((s) => s.addToast)
  const updateStats = useStatsStore((s) => s.updateStats)
  const queryClient = useQueryClient()
  const selectedProvider = useProviderFilterStore((s) => s.selectedProvider)

  const [currentFolder, setCurrentFolder] = useState('root')
  const [breadcrumb, setBreadcrumb] = useState<Breadcrumb[]>([{ id: 'root', name: 'Mi Drive' }])
  const [showNewFolder, setShowNewFolder] = useState(false)
  const [newFolderName, setNewFolderName] = useState('')
  const [renaming, setRenaming] = useState<DriveFile | null>(null)
  const [renameValue, setRenameValue] = useState('')
  const [moving, setMoving] = useState<DriveFile | null>(null)
  const [folders, setFolders] = useState<DriveFile[]>([])
  const [copying, setCopying] = useState<Record<string, boolean>>({})
  const [deleting, setDeleting] = useState<Record<string, boolean>>({})
  const [showDuplicates, setShowDuplicates] = useState(false)
  const [organizeResult, setOrganizeResult] = useState<OrganizeResult | null>(null)
  const [showOrganize, setShowOrganize] = useState(false)
  const [onlyMedia, setOnlyMedia] = useState(false)
  const [confirmDialog, setConfirmDialog] = useState<{
    open: boolean; title: string; itemCount: number; items: ConfirmItem[]; pendingAction: (() => void) | null
  }>({ open: false, title: '', itemCount: 0, items: [], pendingAction: null })

  // ─── Queries ─────────────────────────────────────────

  const filesQuery = useQuery({
    queryKey: ['drive-folder', currentFolder, selectedProvider],
    queryFn: async () => {
      try {
        const data = await api.getFolderContents(currentFolder, 100, selectedProvider)
        const fileCount = data.filter((f) => !isFolder(f)).length
        updateStats({ files: fileCount })
        return data
      } catch (e) {
        if (e instanceof ApiError) {
          if (e.code === 'PROVIDER_NOT_CONNECTED') {
            addToast('El proveedor seleccionado no está conectado. Conéctalo desde el panel de conexiones.', 'error')
          } else if (e.code === 'PROVIDER_REQUIRED') {
            addToast('Se requiere seleccionar un proveedor específico para esta operación.', 'warning')
          }
        }
        throw e
      }
    },
  })

  const duplicatesQuery = useQuery({
    queryKey: ['drive-duplicates'],
    queryFn: () => api.getDuplicates(),
    enabled: showDuplicates,
    staleTime: 60_000,
  })

  // ─── Mutations ───────────────────────────────────────

  const createFolderMutation = useMutation({
    mutationFn: (name: string) => api.createFolder(name, currentFolder === 'root' ? null : currentFolder),
    onSuccess: (_data, name) => {
      addToast(`Carpeta "${name}" creada`, 'success')
      setNewFolderName('')
      setShowNewFolder(false)
      queryClient.invalidateQueries({ queryKey: ['drive-folder', currentFolder] })
    },
    onError: (e: Error) => addToast(`Error creando carpeta: ${e.message}`, 'error'),
  })

  // Organizar: primero se calcula el plan (sin mover nada) y se muestra para confirmar
  const planQuery = useQuery({
    queryKey: ['drive-organize-plan', currentFolder, onlyMedia],
    queryFn: () => api.planDriveOrganize(currentFolder, onlyMedia),
    enabled: showOrganize,
    staleTime: 0,
    gcTime: 0,
  })

  useEffect(() => {
    if (planQuery.error) {
      addToast(`Error calculando el plan: ${(planQuery.error as Error).message}`, 'error')
      setShowOrganize(false)
    }
  }, [planQuery.error, addToast])

  const organizeMutation = useMutation({
    mutationFn: (excludeIds: string[]) => api.executeDriveOrganize(currentFolder, onlyMedia, excludeIds),
    onSuccess: (result) => {
      setOrganizeResult(result)
      setShowOrganize(false)
      addToast(
        result.failed
          ? `${result.moved} archivos movidos, ${result.failed} con error`
          : `${result.moved} archivos movidos`,
        result.failed ? 'warning' : 'success',
      )
      queryClient.invalidateQueries({ queryKey: ['drive-folder'] })
    },
    onError: (e: Error) => addToast(`Error organizando: ${e.message}`, 'error'),
  })

  const removeDupesMutation = useMutation({
    mutationFn: (confirmed: boolean) => api.runDriveAgent('remove_duplicates', { confirmed }),
    onSuccess: (data, confirmed) => {
      if (data?.requires_confirmation && !confirmed) {
        const preview = data.preview || { count: 0, items: [] }
        setConfirmDialog({
          open: true, title: 'Eliminar duplicados', itemCount: preview.count || 0,
          items: (preview.items || []).map((item) => ({ id: item.id, name: item.name || item.id, reason: item.reason || 'duplicado' })),
          pendingAction: () => removeDupesMutation.mutate(true),
        })
        return
      }
      addToast(`${data?.deleted || 0} duplicados eliminados`, 'success')
      queryClient.invalidateQueries({ queryKey: ['drive-folder'] })
      queryClient.invalidateQueries({ queryKey: ['drive-duplicates'] })
    },
    onError: (e: Error) => addToast(`Error eliminando duplicados: ${e.message}`, 'error'),
  })

  // ─── Handlers ────────────────────────────────────────

  const navigateToFolder = (folderId: string, folderName: string) => {
    setCurrentFolder(folderId)
    setBreadcrumb((prev) => [...prev, { id: folderId, name: folderName }])
  }

  const navigateToBreadcrumb = (index: number) => {
    const target = breadcrumb[index]!
    setCurrentFolder(target.id)
    setBreadcrumb((prev) => prev.slice(0, index + 1))
  }

  const goUp = () => {
    if (breadcrumb.length > 1) navigateToBreadcrumb(breadcrumb.length - 2)
  }

  const startRename = (file: DriveFile) => {
    setRenaming(file)
    setRenameValue(file.name)
  }

  const doRename = async () => {
    if (!renaming || !renameValue.trim() || renameValue === renaming.name) {
      setRenaming(null)
      return
    }
    try {
      await api.renameFile(renaming.id, renameValue.trim())
      addToast(`Renombrado a "${renameValue.trim()}"`, 'success')
      setRenaming(null)
      queryClient.invalidateQueries({ queryKey: ['drive-folder', currentFolder] })
    } catch (e) {
      addToast(`Error renombrando: ${(e as Error).message}`, 'error')
    }
  }

  const doCopy = async (file: DriveFile) => {
    setCopying((prev) => ({ ...prev, [file.id]: true }))
    try {
      const copied = await api.copyFile(file.id, `${file.name} (copia)`)
      addToast(`"${copied.name}" copiado`, 'success')
      queryClient.invalidateQueries({ queryKey: ['drive-folder', currentFolder] })
    } catch (e) {
      addToast(`Error copiando: ${(e as Error).message}`, 'error')
    }
    setCopying((prev) => ({ ...prev, [file.id]: false }))
  }

  const startMove = async (file: DriveFile) => {
    setMoving(file)
    try {
      const root = await api.getFolderContents('root', 200)
      setFolders(root.filter((f) => isFolder(f) && f.id !== file.id))
    } catch (e) {
      addToast(`Error cargando carpetas: ${(e as Error).message}`, 'error')
      setMoving(null)
    }
  }

  const doMove = async (targetFolderId: string) => {
    if (!moving) return
    try {
      await api.moveFile(moving.id, targetFolderId)
      addToast(`"${moving.name}" movido`, 'success')
      setMoving(null)
      queryClient.invalidateQueries({ queryKey: ['drive-folder', currentFolder] })
    } catch (e) {
      addToast(`Error moviendo: ${(e as Error).message}`, 'error')
    }
  }

  const deleteFile = async (file: DriveFile, confirmed = false) => {
    setDeleting((prev) => ({ ...prev, [file.id]: true }))
    try {
      const data = await api.runDriveAgent('delete_file', { confirmed, file_id: file.id })
      if (data?.requires_confirmation && !confirmed) {
        const preview = data.preview || { count: 1, items: [] }
        setConfirmDialog({
          open: true, title: 'Eliminar archivo', itemCount: preview.count || 1,
          items: (preview.items || [{ id: file.id, name: file.name, reason: 'eliminación manual' }])
            .map((item) => ({ id: item.id, name: item.name || item.id, reason: item.reason || 'eliminación manual' })),
          pendingAction: () => deleteFile(file, true),
        })
        setDeleting((prev) => ({ ...prev, [file.id]: false }))
        return
      }
      addToast(`"${file.name}" eliminado`, 'success')
      queryClient.invalidateQueries({ queryKey: ['drive-folder', currentFolder] })
    } catch (e) {
      addToast(`Error eliminando: ${(e as Error).message}`, 'error')
    }
    setDeleting((prev) => ({ ...prev, [file.id]: false }))
  }

  const loadDuplicates = () => {
    setShowDuplicates(true)
    queryClient.invalidateQueries({ queryKey: ['drive-duplicates'] })
  }

  const handleConfirm = () => {
    const { pendingAction } = confirmDialog
    setConfirmDialog((prev) => ({ ...prev, open: false }))
    if (pendingAction) pendingAction()
  }

  // ─── Derived State ───────────────────────────────────

  const files = filesQuery.data || []
  const duplicates = duplicatesQuery.data || {}
  const dupeCount = useMemo(
    () => Object.values(duplicates).reduce((sum, arr) => sum + (arr as DriveFile[]).length - 1, 0),
    [duplicates],
  )

  const sortedFiles = useMemo(() =>
    [...files].sort((a, b) => {
      const aF = isFolder(a) ? 0 : 1
      const bF = isFolder(b) ? 0 : 1
      if (aF !== bF) return aF - bF
      return a.name.localeCompare(b.name)
    }),
    [files],
  )

  // ─── Render ──────────────────────────────────────────

  return (
    <div>
      {/* Breadcrumb */}
      <div className="drive-breadcrumb">
        {breadcrumb.map((crumb, i) => (
          <span key={crumb.id} className="breadcrumb-item">
            {i > 0 && <span className="breadcrumb-sep">/</span>}
            <button className="btn ghost sm" onClick={() => navigateToBreadcrumb(i)}
              style={{ fontWeight: i === breadcrumb.length - 1 ? 600 : 400 }}>
              {i === 0 ? '🏠' : '📁'} {crumb.name}
            </button>
          </span>
        ))}
      </div>

      {/* Actions */}
      <div className="actions">
        {breadcrumb.length > 1 && <button className="btn" onClick={goUp}>⬆️ Subir</button>}
        <button className="btn" onClick={() => queryClient.invalidateQueries({ queryKey: ['drive-folder', currentFolder] })} disabled={filesQuery.isFetching}>
          {filesQuery.isFetching ? '⏳' : '🔄'} Recargar
        </button>
        <button className="btn" onClick={() => setShowNewFolder(true)}>➕ Nueva carpeta</button>
        <button className="btn" onClick={loadDuplicates} disabled={duplicatesQuery.isFetching}>
          {duplicatesQuery.isFetching ? '⏳ Buscando...' : '🔍 Duplicados'}
        </button>
        <button className="btn primary" onClick={() => setShowOrganize(true)} disabled={organizeMutation.isPending}
          title={`Ordenar por tipo y fecha los archivos de "${breadcrumb[breadcrumb.length - 1]?.name}"`}>
          {organizeMutation.isPending ? '⏳ Organizando...' : '🗂️ Organizar esta carpeta'}
        </button>
        {showDuplicates && dupeCount > 0 && (
          <button className="btn danger" onClick={() => removeDupesMutation.mutate(false)} disabled={removeDupesMutation.isPending}>
            {removeDupesMutation.isPending ? '⏳ Eliminando...' : '🗑️ Eliminar duplicados'}
          </button>
        )}
      </div>

      {/* New folder form */}
      {showNewFolder && (
        <div className="inline-form">
          <input type="text" value={newFolderName} onChange={(e) => setNewFolderName(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && createFolderMutation.mutate(newFolderName.trim())}
            placeholder="Nombre de la carpeta..." className="form-input" autoFocus aria-label="Nombre de nueva carpeta" />
          <button className="btn primary sm" onClick={() => createFolderMutation.mutate(newFolderName.trim())}
            disabled={createFolderMutation.isPending || !newFolderName.trim()}>
            {createFolderMutation.isPending ? '⏳' : '✅'} Crear
          </button>
          <button className="btn ghost sm" onClick={() => { setShowNewFolder(false); setNewFolderName('') }}>✕</button>
        </div>
      )}

      {/* Rename form */}
      {renaming && (
        <div className="inline-form highlighted">
          <span>✏️ Renombrar:</span>
          <input type="text" value={renameValue} onChange={(e) => setRenameValue(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter') doRename(); if (e.key === 'Escape') setRenaming(null) }}
            className="form-input" autoFocus aria-label="Nuevo nombre del archivo" />
          <button className="btn primary sm" onClick={doRename}>✅</button>
          <button className="btn ghost sm" onClick={() => setRenaming(null)}>✕</button>
        </div>
      )}

      {/* Move picker */}
      {moving && (
        <div className="move-picker">
          <div className="move-picker-header">
            <strong>📦 Mover &quot;{moving.name}&quot; a:</strong>
            <button className="btn ghost sm" onClick={() => setMoving(null)}>✕</button>
          </div>
          <div className="move-picker-list">
            <button className="btn ghost sm move-option" onClick={() => doMove('root')}>🏠 Mi Drive (raíz)</button>
            {folders.map((f) => (
              <button key={f.id} className="btn ghost sm move-option" onClick={() => doMove(f.id)}>📁 {f.name}</button>
            ))}
            {folders.length === 0 && <div className="move-picker-empty">No hay carpetas disponibles</div>}
          </div>
        </div>
      )}

      {/* Organize result */}
      {organizeResult && (
        <div className="result-panel" role="status">
          <div className="result-header">
            <strong>
              {organizeResult.failed ? '⚠️' : '✅'} {organizeResult.moved} movidos
              {organizeResult.failed > 0 && `, ${organizeResult.failed} con error`}
            </strong>
            <button className="btn ghost sm" onClick={() => setOrganizeResult(null)} aria-label="Cerrar resultado">✕</button>
          </div>
          <div className="result-body">
            <div className="result-steps">
              {/* Los errores primero: son los que requieren atención */}
              {[...organizeResult.results]
                .sort((a, b) => Number(!!b.error) - Number(!!a.error))
                .slice(0, 20)
                .map((r) => (
                  <div key={r.id} className="result-step">
                    <span className="step-icon">{r.error ? '❌' : '✅'}</span>
                    <span className="step-target">{r.name}</span>
                    <span className="step-result">{r.error || r.action_taken}</span>
                  </div>
                ))}
              {organizeResult.results.length > 20 && (
                <div className="result-step file-meta">y {organizeResult.results.length - 20} más</div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Duplicates */}
      {showDuplicates && dupeCount > 0 && (
        <div className="result-panel">
          <div className="result-header">
            <strong>⚠️ {dupeCount} duplicados encontrados</strong>
            <button className="btn ghost sm" onClick={() => setShowDuplicates(false)}>✕</button>
          </div>
          <div className="result-body">
            {Object.entries(duplicates).map(([name, items]) => (
              <div key={name} className="dupe-item">
                <span className="dupe-name">{name}</span>
                <span className="dupe-count">{(items as DriveFile[]).length} copias</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* File table */}
      {filesQuery.isLoading ? (
        <div className="loading"><div className="spinner" />Cargando archivos...</div>
      ) : sortedFiles.length === 0 ? (
        <div className="empty">Carpeta vacía</div>
      ) : (
        <div className="table-container">
          <table>
            <thead>
              <tr>
                <th style={{ width: 40 }}><span className="sr-only">Tipo</span></th>
                <th>Nombre</th>
                <th className="col-optional">Tamaño</th>
                <th className="col-optional">Modificado</th>
                <th style={{ width: 160 }}>Acciones</th>
              </tr>
            </thead>
            <tbody>
              {sortedFiles.map((file) => (
                <tr key={file.id}>
                  <td style={{ textAlign: 'center' }} aria-hidden="true">{getEmoji(file.mimeType)}</td>
                  <td className="file-name-cell">
                    <ProviderBadge provider={file.provider} />
                    {isFolder(file) ? (
                      <button className="btn ghost sm" onClick={() => navigateToFolder(file.id, file.name)}
                        style={{ fontWeight: 500, padding: '2px 4px' }}>{file.name}</button>
                    ) : file.name}
                  </td>
                  <td className="file-meta col-optional">{isFolder(file) ? '—' : formatSize(file.size)}</td>
                  <td className="file-meta col-optional">{file.modifiedTime?.split('T')[0] || '—'}</td>
                  <td>
                    <div className="file-actions">
                      <button className="btn sm" onClick={() => startRename(file)} title="Renombrar" aria-label={`Renombrar ${file.name}`}>✏️</button>
                      <button className="btn sm" onClick={() => startMove(file)} title="Mover" aria-label={`Mover ${file.name}`}>📦</button>
                      {!isFolder(file) && (
                        <button className="btn sm" onClick={() => doCopy(file)} disabled={copying[file.id]} title="Copiar" aria-label={`Copiar ${file.name}`}>
                          {copying[file.id] ? '⏳' : '📋'}
                        </button>
                      )}
                      <button className="btn sm danger" disabled={deleting[file.id]} onClick={() => deleteFile(file)} title="Eliminar" aria-label={`Eliminar ${file.name}`}>
                        {deleting[file.id] ? '⏳' : '🗑️'}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <OrganizePreviewDialog
        open={showOrganize}
        plan={planQuery.data ?? null}
        loading={planQuery.isFetching}
        executing={organizeMutation.isPending}
        onlyMedia={onlyMedia}
        onOnlyMediaChange={setOnlyMedia}
        onConfirm={(excludeIds) => organizeMutation.mutate(excludeIds)}
        onCancel={() => setShowOrganize(false)}
      />

      <ConfirmDialog open={confirmDialog.open} title={confirmDialog.title}
        itemCount={confirmDialog.itemCount} items={confirmDialog.items}
        onConfirm={handleConfirm} onCancel={() => setConfirmDialog((prev) => ({ ...prev, open: false }))} />
    </div>
  )
}
