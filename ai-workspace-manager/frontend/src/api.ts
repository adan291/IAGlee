/**
 * Cliente API centralizado con retry, interceptors y manejo de errores robusto.
 */

import type {
  Email,
  EmailDetail,
  EmailClassification,
  DriveFile,
  Agent,
  Skill,
  GmailLabel,
  Connection,
  AIStatus,
  QuickActionPlan,
  QuickActionResult,
  AgentResult,
  HookLogEntry,
  OrganizePlan,
  OrganizeResult,
} from './types'
import type { ProviderFilterValue } from './stores/useProviderFilterStore'
import { buildProviderParam } from './lib/providerParam'

const API_BASE = ''
const MAX_RETRIES = 2
const RETRY_DELAY = 1000

export class ApiError extends Error {
  status: number
  code: string

  constructor(message: string, status: number, code: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function isRetriable(status: number): boolean {
  return status >= 500 || status === 0
}

async function request<T>(url: string, options: RequestInit = {}, retries = MAX_RETRIES): Promise<T> {
  const config: RequestInit = {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  }

  let lastError: Error | null = null

  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      const res = await fetch(`${API_BASE}${url}`, config)

      if (res.status === 401) {
        const err = await res.json().catch(() => ({}))
        if (err.code === 'PROVIDER_NOT_CONNECTED') {
          throw new ApiError(
            err.detail || 'El proveedor solicitado no está conectado',
            401,
            'PROVIDER_NOT_CONNECTED',
          )
        }
        throw new ApiError('NOT_AUTHENTICATED', 401, 'AUTH_REQUIRED')
      }

      if (res.status === 400) {
        const err = await res.json().catch(() => ({}))
        if (err.code === 'PROVIDER_REQUIRED') {
          throw new ApiError(
            err.detail || 'Se requiere especificar un proveedor para esta operación',
            400,
            'PROVIDER_REQUIRED',
          )
        }
        throw new ApiError(err.detail || `Error ${res.status}`, 400, err.code || 'BAD_REQUEST')
      }

      if (res.status === 429) {
        const err = await res.json().catch(() => ({}))
        const retryAfter = err.retry_after || 60
        throw new ApiError(
          err.detail || `Rate limit alcanzado. Reintenta en ${retryAfter}s`,
          429,
          'RATE_LIMITED',
        )
      }

      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        const error = new ApiError(
          err.detail || `Error ${res.status}`,
          res.status,
          err.code || 'UNKNOWN',
        )

        if (isRetriable(res.status) && attempt < retries) {
          lastError = error
          await delay(RETRY_DELAY * (attempt + 1))
          continue
        }
        throw error
      }

      const json = await res.json()
      return (json.data !== undefined ? json.data : json) as T
    } catch (e) {
      if (e instanceof ApiError) throw e

      if (attempt < retries) {
        lastError = e as Error
        await delay(RETRY_DELAY * (attempt + 1))
        continue
      }
      throw new ApiError(
        (e as Error).message || 'Error de conexión',
        0,
        'NETWORK_ERROR',
      )
    }
  }

  throw lastError || new ApiError('Error desconocido', 0, 'UNKNOWN')
}

// ─── Email Response Types ────────────────────────────────

interface EmailsResponse {
  emails: Email[]
  nextPageToken?: string | null
  totalEstimate?: number
}

interface ClassificationsMap {
  [emailId: string]: EmailClassification
}

// ─── API Client ──────────────────────────────────────────

export const api = {
  // Gmail
  getEmails: (query = '', max = 20, pageToken = '', provider?: ProviderFilterValue) =>
    request<EmailsResponse | Email[]>(
      `/gmail/emails?query=${encodeURIComponent(query)}&max_results=${max}${pageToken ? `&page_token=${pageToken}` : ''}${provider ? buildProviderParam(provider) : ''}`,
    ),
  getEmail: (msgId: string) => request<EmailDetail>(`/gmail/email/${msgId}`),
  classifyEmail: (msgId: string) =>
    request<{ classification: EmailClassification }>(`/gmail/email/${msgId}/classify`, { method: 'POST' }),
  classifyAllLocal: (max = 20) =>
    request<ClassificationsMap>(`/gmail/emails/classify-local?max_results=${max}`),
  getLabels: () => request<GmailLabel[]>('/gmail/labels'),
  autoOrganizeGmail: (max = 10) =>
    request<AgentResult>(`/gmail/auto-organize?max_emails=${max}`, { method: 'POST' }),

  // Drive
  getFiles: (query = '', max = 50, provider?: ProviderFilterValue) =>
    request<DriveFile[]>(`/drive/files?query=${encodeURIComponent(query)}&max_results=${max}${provider ? buildProviderParam(provider) : ''}`),
  getFolderContents: (folderId = 'root', max = 100, provider?: ProviderFilterValue) =>
    request<DriveFile[]>(`/drive/folder/${folderId}?max_results=${max}${provider ? buildProviderParam(provider) : ''}`),
  getFileInfo: (fileId: string) => request<DriveFile>(`/drive/file/${fileId}`),
  createFolder: (name: string, parentId: string | null = null) =>
    request<{ id: string; name: string }>('/drive/folder', {
      method: 'POST',
      body: JSON.stringify({ name, parent_id: parentId }),
    }),
  renameFile: (fileId: string, newName: string) =>
    request<DriveFile>('/drive/rename', {
      method: 'POST',
      body: JSON.stringify({ file_id: fileId, new_name: newName }),
    }),
  copyFile: (fileId: string, newName: string | null = null) =>
    request<DriveFile>('/drive/copy', {
      method: 'POST',
      body: JSON.stringify({ file_id: fileId, new_name: newName }),
    }),
  moveFile: (fileId: string, newParentId: string) =>
    request<{ moved: boolean }>('/drive/move', {
      method: 'POST',
      body: JSON.stringify({ file_id: fileId, new_parent_id: newParentId }),
    }),
  getDuplicates: () => request<Record<string, DriveFile[]>>('/drive/duplicates'),
  /** Calcula el plan de organización de una carpeta sin mover nada. */
  planDriveOrganize: (folderId = 'root', onlyMedia = false) =>
    request<OrganizePlan>('/drive/auto-organize', {
      method: 'POST',
      body: JSON.stringify({ folder_id: folderId, only_media: onlyMedia, dry_run: true }),
    }),
  /** Ejecuta la organización. El servidor recalcula el plan y omite excludeIds. */
  executeDriveOrganize: (folderId: string, onlyMedia: boolean, excludeIds: string[]) =>
    request<OrganizeResult>(
      '/drive/auto-organize',
      {
        method: 'POST',
        body: JSON.stringify({ folder_id: folderId, only_media: onlyMedia, dry_run: false, exclude_ids: excludeIds }),
      },
      0, // no reintentar: repetir una ejecución movería archivos dos veces
    ),

  // Command
  sendCommand: (instruction: string) =>
    request<AgentResult>('/command', { method: 'POST', body: JSON.stringify({ instruction }) }),

  // Agents
  getAgents: () => request<{ agents: Agent[] }>('/agents'),
  runEmailAgent: (task: string, params: Record<string, unknown> = {}) => {
    const { confirmed, ...rest } = params as { confirmed?: boolean; [key: string]: unknown }
    return request<AgentResult>('/agents/email', {
      method: 'POST',
      body: JSON.stringify({ task, params: rest, confirmed }),
    })
  },
  runDriveAgent: (task: string, params: Record<string, unknown> = {}) => {
    const { confirmed, ...rest } = params as { confirmed?: boolean; [key: string]: unknown }
    return request<AgentResult>('/agents/drive', {
      method: 'POST',
      body: JSON.stringify({ task, params: rest, confirmed }),
    })
  },
  runCommandAgent: (instruction: string) =>
    request<AgentResult>('/agents/command', { method: 'POST', body: JSON.stringify({ instruction }) }),
  planOnly: (instruction: string) =>
    request<AgentResult>('/agents/command/plan', { method: 'POST', body: JSON.stringify({ instruction }) }),

  // Skills
  getSkills: () => request<{ skills: Skill[] }>('/skills'),
  executeSkill: (skillName: string, params: Record<string, unknown> = {}) =>
    request<Record<string, unknown>>('/skills/execute', {
      method: 'POST',
      body: JSON.stringify({ skill_name: skillName, params }),
    }),

  // Hooks
  getHooks: () => request<{ hooks: Record<string, string[]> }>('/hooks'),
  getHookLog: (limit = 50) => request<{ log: HookLogEntry[] }>(`/hooks/log?limit=${limit}`),
  triggerHook: (event: string) => request<unknown>(`/hooks/trigger/${event}`, { method: 'POST' }),

  // Steering
  getSteeringRules: () => request<unknown>('/steering/rules'),
  reloadSteering: () => request<unknown>('/steering/reload', { method: 'POST' }),

  // MCP
  getMCPTools: () => request<unknown>('/mcp/tools'),
  executeMCPTool: (toolName: string, args: Record<string, unknown> = {}) =>
    request<unknown>('/mcp/execute', {
      method: 'POST',
      body: JSON.stringify({ tool_name: toolName, arguments: args }),
    }),

  // Quick Actions
  quickActionClean: (maxEmails = 20) =>
    request<QuickActionPlan>('/quick-actions/clean', {
      method: 'POST',
      body: JSON.stringify({ max_emails: maxEmails }),
    }),
  quickActionAutoLabel: (maxEmails = 20) =>
    request<QuickActionPlan>('/quick-actions/auto-label', {
      method: 'POST',
      body: JSON.stringify({ max_emails: maxEmails }),
    }),
  quickActionOrganize: (maxEmails = 20) =>
    request<QuickActionPlan>('/quick-actions/organize', {
      method: 'POST',
      body: JSON.stringify({ max_emails: maxEmails }),
    }),
  quickActionCustom: (prompt: string, actionType: string, maxEmails = 20) =>
    request<QuickActionPlan>('/quick-actions/custom', {
      method: 'POST',
      body: JSON.stringify({ prompt, action_type: actionType, max_emails: maxEmails }),
    }),
  quickActionExecute: (plan: QuickActionPlan, excludedIds: string[] = []) =>
    request<QuickActionResult>('/quick-actions/execute', {
      method: 'POST',
      body: JSON.stringify({ plan, excluded_ids: excludedIds }),
    }),

  // AI Provider
  getAIStatus: () => request<AIStatus>('/ai/status'),
  resetAIProvider: () => request<{ provider: string }>('/ai/reset', { method: 'POST' }),

  // Connections
  getConnections: () => request<Connection[]>('/auth/connections'),
  disconnectProvider: (providerId: string) =>
    request<{ message: string }>(`/connections/${providerId}`, { method: 'DELETE' }),
  getProviders: () => request<unknown>('/providers'),
  getAuthStatus: () => request<unknown>('/auth/status'),
}
