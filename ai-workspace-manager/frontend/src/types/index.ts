// ─── API Response Types ──────────────────────────────────

export interface Email {
  id: string
  from: string
  subject: string
  snippet?: string
  date?: string
  labels?: string[]
  provider?: string
}

export interface EmailDetail extends Email {
  to: string
  body?: string
  body_html?: string
}

export interface EmailClassification {
  category: string
  tags?: string[]
}

export interface DriveFile {
  id: string
  name: string
  mimeType: string
  size?: string
  modifiedTime?: string
  provider?: string
}

export interface Agent {
  name: string
  description: string
  tasks?: string[]
}

export interface Skill {
  name: string
  description: string
  agent: string
}

export interface GmailLabel {
  id: string
  name: string
  type?: string
  total: number
  unread: number
}

export interface Connection {
  id: string
  name: string
  icon: string
  services: string[]
  connected: boolean
  login_url: string
  requires_reauth?: boolean
  last_verified?: string | null
  provider_name?: string
}

export interface AIStatus {
  active_provider: string
  configured_provider: string
  gemini_failures?: number
}

// ─── Quick Actions ───────────────────────────────────────

export interface QuickActionItem {
  id: string
  subject: string
  from: string
  action: 'archive' | 'delete' | 'label' | 'keep'
  label?: string
  reason: string
}

export interface QuickActionPlan {
  items: QuickActionItem[]
  summary?: string
}

export interface QuickActionResult {
  succeeded: number
  failed: number
  skipped: number
}

// ─── Agent Execution ─────────────────────────────────────

export interface AgentResult {
  summary?: string
  steps?: AgentStep[]
  requires_confirmation?: boolean
  preview?: {
    count: number
    items: Array<{ id: string; name?: string; subject?: string; reason?: string }>
  }
  deleted?: number
  processed?: number
  results?: Array<{ name?: string; subject?: string; id?: string; action_taken?: string }>
}

// ─── Organización de Drive ───────────────────────────────

export interface OrganizePlanItem {
  id: string
  name: string
  mimeType: string
  target_folder: string
  category: string
  /** 'captura' = fecha EXIF de la foto, 'subida' = fecha de subida a Drive */
  date_source?: 'captura' | 'subida' | null
}

export interface OrganizePlan {
  dry_run: true
  count: number
  items: OrganizePlanItem[]
}

export interface OrganizeResult {
  dry_run: false
  processed: number
  moved: number
  failed: number
  results: Array<{ id: string; name: string; action_taken: string | null; error?: string }>
}

export interface AgentStep {
  action?: string
  target?: string
  result?: string
  success?: boolean
}

// ─── Custom Actions ──────────────────────────────────────

export interface CustomAction {
  id: string
  name: string
  icon: string
  prompt: string
  actionType: 'label' | 'archive' | 'delete' | 'classify'
  createdAt: string
}

// ─── Confirm Dialog ──────────────────────────────────────

export interface ConfirmItem {
  id: string
  name: string
  reason: string
}

// ─── Hooks ───────────────────────────────────────────────

export interface HookLogEntry {
  hook: string
  event: string
  status: string
  timestamp?: string
}
