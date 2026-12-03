import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api'
import { useToastStore } from '../stores/useToastStore'
import ConfirmDialog from './ConfirmDialog'
import type { Agent, Skill, ConfirmItem, HookLogEntry } from '../types'

// ─── Constants ───────────────────────────────────────────

interface TaskDef { task: string; label: string; desc: string }

const AGENT_TASKS: Record<string, TaskDef[]> = {
  email_agent: [
    { task: 'classify', label: '🏷️ Clasificar', desc: 'Clasifica correos sin actuar' },
    { task: 'organize', label: '📂 Organizar', desc: 'Clasifica y ejecuta acciones' },
    { task: 'clean_newsletters', label: '🧹 Newsletters', desc: 'Archiva newsletters' },
    { task: 'clean_spam', label: '🗑️ Spam', desc: 'Elimina spam' },
    { task: 'label_all', label: '🏷️ Etiquetar', desc: 'Etiqueta todos los correos' },
  ],
  drive_agent: [
    { task: 'classify', label: '🏷️ Clasificar', desc: 'Clasifica archivos sin mover' },
    { task: 'organize', label: '📂 Organizar', desc: 'Mueve archivos a carpetas' },
    { task: 'find_duplicates', label: '🔍 Duplicados', desc: 'Encuentra duplicados' },
    { task: 'remove_duplicates', label: '🗑️ Limpiar dupes', desc: 'Elimina duplicados' },
    { task: 'create_structure', label: '📁 Estructura', desc: 'Crea carpetas base' },
  ],
}

const AGENT_META: Record<string, { icon: string; color: string }> = {
  email_agent: { icon: '📧', color: 'var(--danger)' },
  drive_agent: { icon: '📁', color: 'var(--info)' },
  command_agent: { icon: '🧠', color: 'var(--primary)' },
}

const SKILL_ICONS: Record<string, string> = {
  clean_newsletters: '🧹', organize_drive: '📂', save_invoices: '💰', remove_duplicates: '🗑️',
}

interface ActivityEntry { agent: string; task: string; status: string; time: string }

// ─── Component ───────────────────────────────────────────

export default function AgentsPanel() {
  const addToast = useToastStore((s) => s.addToast)
  const queryClient = useQueryClient()

  const [activityLog, setActivityLog] = useState<ActivityEntry[]>([])
  const [loading, setLoading] = useState<Record<string, boolean>>({})
  const [section, setSection] = useState<'agents' | 'skills' | 'hooks' | 'activity'>('agents')
  const [confirmDialog, setConfirmDialog] = useState<{
    open: boolean; title: string; itemCount: number; items: ConfirmItem[]
    pendingAgent: string | null; pendingTask: string | null
  }>({ open: false, title: '', itemCount: 0, items: [], pendingAgent: null, pendingTask: null })

  // ─── Queries ─────────────────────────────────────────

  const { data: agentsData } = useQuery({
    queryKey: ['agents'],
    queryFn: () => api.getAgents(),
    staleTime: 120_000,
  })

  const { data: skillsData } = useQuery({
    queryKey: ['skills'],
    queryFn: () => api.getSkills(),
    staleTime: 120_000,
  })

  const { data: hooksData } = useQuery({
    queryKey: ['hooks'],
    queryFn: () => api.getHooks(),
    staleTime: 120_000,
  })

  const { data: hookLogData } = useQuery({
    queryKey: ['hook-log'],
    queryFn: () => api.getHookLog(),
    enabled: section === 'hooks',
    staleTime: 30_000,
  })

  const agents = agentsData?.agents || []
  const skills = skillsData?.skills || []
  const hooks = hooksData?.hooks || {}
  const hookLog = hookLogData?.log || []

  // ─── Handlers ────────────────────────────────────────

  const addLog = (entry: Omit<ActivityEntry, 'time'>) => {
    setActivityLog((prev) => [{ ...entry, time: new Date().toLocaleTimeString() }, ...prev.slice(0, 49)])
  }

  const runAgent = async (agentType: string, task: string, confirmed = false) => {
    const key = `${agentType}.${task}`
    setLoading((prev) => ({ ...prev, [key]: true }))

    if (!confirmed) {
      addLog({ agent: agentType, task, status: '⏳ ejecutando...' })
      addToast(`Ejecutando ${agentType} → ${task}`, 'info')
    }

    try {
      const fn = agentType === 'email_agent' ? api.runEmailAgent : api.runDriveAgent
      const data = await fn(task, { confirmed })

      if (data?.requires_confirmation && !confirmed) {
        const preview = data.preview || { count: 0, items: [] }
        setConfirmDialog({
          open: true,
          title: task === 'clean_spam' ? 'Eliminar correos spam' : 'Eliminar duplicados',
          itemCount: preview.count || 0,
          items: (preview.items || []).map((item) => ({
            id: item.id, name: item.name || item.subject || item.id, reason: item.reason || '',
          })),
          pendingAgent: agentType, pendingTask: task,
        })
        setLoading((prev) => ({ ...prev, [key]: false }))
        return
      }

      addLog({ agent: agentType, task, status: `✅ ${data?.summary || 'completado'}` })
      addToast(`${task} completado`, 'success')
    } catch (e) {
      addLog({ agent: agentType, task, status: `❌ ${(e as Error).message}` })
      addToast(`Error: ${(e as Error).message}`, 'error')
    }
    setLoading((prev) => ({ ...prev, [key]: false }))
  }

  const runSkill = async (skillName: string) => {
    setLoading((prev) => ({ ...prev, [skillName]: true }))
    addLog({ agent: 'skill', task: skillName, status: '⏳ ejecutando...' })
    addToast(`Ejecutando skill: ${skillName}`, 'info')
    try {
      const data = await api.executeSkill(skillName)
      const summary = data?.archived != null ? `${data.archived} archivados`
        : data?.moved != null ? `${data.moved} movidos`
        : data?.removed != null ? `${data.removed} eliminados`
        : 'completado'
      addLog({ agent: 'skill', task: skillName, status: `✅ ${summary}` })
      addToast(`${skillName}: ${summary}`, 'success')
    } catch (e) {
      addLog({ agent: 'skill', task: skillName, status: `❌ ${(e as Error).message}` })
      addToast(`Error: ${(e as Error).message}`, 'error')
    }
    setLoading((prev) => ({ ...prev, [skillName]: false }))
  }

  const handleConfirm = () => {
    const { pendingAgent, pendingTask } = confirmDialog
    setConfirmDialog((prev) => ({ ...prev, open: false }))
    if (pendingAgent && pendingTask) runAgent(pendingAgent, pendingTask, true)
  }

  // ─── Render ──────────────────────────────────────────

  return (
    <div>
      <div className="actions" style={{ marginBottom: 16 }}>
        {(['agents', 'skills', 'hooks', 'activity'] as const).map((s) => (
          <button key={s} className={`btn ${section === s ? 'primary' : ''}`}
            onClick={() => setSection(s)}>
            {s === 'agents' && '🤖 Agentes'}
            {s === 'skills' && '⚡ Skills'}
            {s === 'hooks' && '🔗 Hooks'}
            {s === 'activity' && '📋 Actividad'}
          </button>
        ))}
      </div>

      {section === 'agents' && (
        <div>
          {agents.map((agent: Agent) => {
            const meta = AGENT_META[agent.name] || { icon: '🤖', color: 'var(--text)' }
            const tasks = AGENT_TASKS[agent.name]
            return (
              <div key={agent.name} className="agent-card">
                <div className="agent-header">
                  <div>
                    <div className="agent-name"><span>{meta.icon}</span> {agent.name}</div>
                    <div className="agent-desc">{agent.description}</div>
                  </div>
                  <span className="badge active">activo</span>
                </div>
                {tasks && (
                  <div className="agent-tasks">
                    {tasks.map((t) => {
                      const key = `${agent.name}.${t.task}`
                      return (
                        <button key={t.task} className="btn sm" disabled={loading[key]}
                          onClick={() => runAgent(agent.name, t.task)} title={t.desc}>
                          {loading[key] ? '⏳' : ''} {t.label}
                        </button>
                      )
                    })}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}

      {section === 'skills' && (
        <div className="table-container">
          <table>
            <thead><tr><th>Skill</th><th>Descripción</th><th>Agente</th><th></th></tr></thead>
            <tbody>
              {skills.map((skill: Skill) => (
                <tr key={skill.name}>
                  <td>{SKILL_ICONS[skill.name] || '⚡'} {skill.name}</td>
                  <td style={{ color: 'var(--text-secondary)' }}>{skill.description}</td>
                  <td><span className="badge trabajo">{skill.agent}</span></td>
                  <td>
                    <button className="btn sm primary" disabled={loading[skill.name]} onClick={() => runSkill(skill.name)}>
                      {loading[skill.name] ? '⏳' : '▶'} Ejecutar
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {section === 'hooks' && (
        <div>
          <div className="card">
            <div className="card-title">🔗 Hooks registrados</div>
            {Object.entries(hooks).length === 0 ? (
              <p style={{ color: 'var(--text-muted)', marginTop: 8, fontSize: '0.85rem' }}>No hay hooks registrados</p>
            ) : (
              <div style={{ marginTop: 10 }}>
                {Object.entries(hooks).map(([event, names]) => (
                  <div key={event} className="hook-entry">
                    <span className="badge trabajo">{event}</span>
                    <span className="hook-arrow">→</span>
                    {(names as string[]).map((n) => <span key={n} className="badge newsletter">{n}</span>)}
                  </div>
                ))}
              </div>
            )}
          </div>
          {hookLog.length > 0 && (
            <div className="table-container" style={{ marginTop: 12 }}>
              <table>
                <thead><tr><th>Hook</th><th>Evento</th><th>Estado</th><th>Hora</th></tr></thead>
                <tbody>
                  {hookLog.map((entry: HookLogEntry, i: number) => (
                    <tr key={i}>
                      <td>{entry.hook}</td>
                      <td><span className="badge trabajo">{entry.event}</span></td>
                      <td><span className={`badge ${entry.status === 'ok' ? 'active' : 'error'}`}>{entry.status}</span></td>
                      <td className="file-meta">{entry.timestamp?.split('T')[1]?.slice(0, 8) || ''}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {section === 'activity' && (
        activityLog.length === 0 ? (
          <div className="empty">No hay actividad reciente. Ejecuta un agente o skill para ver resultados aquí.</div>
        ) : (
          <div className="table-container">
            <table>
              <thead><tr><th>Hora</th><th>Agente</th><th>Tarea</th><th>Estado</th></tr></thead>
              <tbody>
                {activityLog.map((entry, i) => (
                  <tr key={i}>
                    <td className="file-meta" style={{ whiteSpace: 'nowrap' }}>{entry.time}</td>
                    <td><span className="badge trabajo">{entry.agent}</span></td>
                    <td>{entry.task}</td>
                    <td style={{ fontSize: '0.84rem' }}>{entry.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      )}

      <ConfirmDialog open={confirmDialog.open} title={confirmDialog.title}
        itemCount={confirmDialog.itemCount} items={confirmDialog.items}
        onConfirm={handleConfirm} onCancel={() => setConfirmDialog((prev) => ({ ...prev, open: false }))} />
    </div>
  )
}
