import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import AgentsPanel from './AgentsPanel'
import { api } from '../api'

vi.mock('../api', () => ({
  api: {
    getAgents: vi.fn(),
    getSkills: vi.fn(),
    getHooks: vi.fn(),
    getHookLog: vi.fn(),
    runEmailAgent: vi.fn(),
    runDriveAgent: vi.fn(),
    executeSkill: vi.fn(),
  },
}))

function renderWithQuery(ui) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 }, mutations: { retry: false } },
  })
  return render(<QueryClientProvider client={queryClient}>{ui}</QueryClientProvider>)
}

const emailAgent = { name: 'email_agent', description: 'Agente de email' }
const driveAgent = { name: 'drive_agent', description: 'Agente de drive' }

beforeEach(() => {
  vi.clearAllMocks()
  api.getAgents.mockResolvedValue({ agents: [emailAgent, driveAgent] })
  api.getSkills.mockResolvedValue({ skills: [] })
  api.getHooks.mockResolvedValue({ hooks: {} })
})

describe('AgentsPanel — ConfirmDialog integration', () => {
  it('shows ConfirmDialog when clean_spam returns requires_confirmation', async () => {
    const addToast = vi.fn()
    api.runEmailAgent.mockResolvedValue({
      requires_confirmation: true,
      preview: {
        count: 2,
        items: [
          { id: '1', name: 'Spam mail', reason: 'spam' },
          { id: '2', name: 'Phishing', reason: 'spam' },
        ],
      },
    })

    renderWithQuery(<AgentsPanel />)
    await waitFor(() => expect(screen.getByText('🗑️ Spam')).toBeTruthy())

    fireEvent.click(screen.getByText('🗑️ Spam'))
    await waitFor(() => expect(screen.getByRole('dialog')).toBeTruthy())

    expect(screen.getByText('Eliminar correos spam')).toBeTruthy()
    expect(screen.getByText('Spam mail')).toBeTruthy()
    expect(screen.getByText('Phishing')).toBeTruthy()
    expect(screen.getByTestId('confirm-count').textContent).toContain('2')
  })

  it('shows ConfirmDialog when remove_duplicates returns requires_confirmation', async () => {
    const addToast = vi.fn()
    api.runDriveAgent.mockResolvedValue({
      requires_confirmation: true,
      preview: {
        count: 1,
        items: [{ id: 'f1', name: 'Copy.pdf', reason: 'duplicado' }],
      },
    })

    renderWithQuery(<AgentsPanel />)
    await waitFor(() => expect(screen.getByText('🗑️ Limpiar dupes')).toBeTruthy())

    fireEvent.click(screen.getByText('🗑️ Limpiar dupes'))
    await waitFor(() => expect(screen.getByRole('dialog')).toBeTruthy())

    expect(screen.getByText('Eliminar duplicados')).toBeTruthy()
    expect(screen.getByText('Copy.pdf')).toBeTruthy()
  })

  it('calls API with confirmed=true when user confirms the dialog', async () => {
    const addToast = vi.fn()
    api.runEmailAgent
      .mockResolvedValueOnce({
        requires_confirmation: true,
        preview: { count: 1, items: [{ id: '1', name: 'Spam', reason: 'spam' }] },
      })
      .mockResolvedValueOnce({ summary: '1 eliminado' })

    renderWithQuery(<AgentsPanel />)
    await waitFor(() => expect(screen.getByText('🗑️ Spam')).toBeTruthy())

    fireEvent.click(screen.getByText('🗑️ Spam'))
    await waitFor(() => expect(screen.getByRole('dialog')).toBeTruthy())

    fireEvent.click(screen.getByText('Confirmar'))
    await waitFor(() => expect(api.runEmailAgent).toHaveBeenCalledTimes(2))

    expect(api.runEmailAgent).toHaveBeenLastCalledWith('clean_spam', { confirmed: true })
  })

  it('closes dialog and does NOT call API again when user cancels', async () => {
    const addToast = vi.fn()
    api.runEmailAgent.mockResolvedValue({
      requires_confirmation: true,
      preview: { count: 1, items: [{ id: '1', name: 'Spam', reason: 'spam' }] },
    })

    renderWithQuery(<AgentsPanel />)
    await waitFor(() => expect(screen.getByText('🗑️ Spam')).toBeTruthy())

    fireEvent.click(screen.getByText('🗑️ Spam'))
    await waitFor(() => expect(screen.getByRole('dialog')).toBeTruthy())

    fireEvent.click(screen.getByText('Cancelar'))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())

    // Only the initial preview call, no second call
    expect(api.runEmailAgent).toHaveBeenCalledTimes(1)
  })

  it('executes non-destructive tasks directly without confirmation dialog', async () => {
    const addToast = vi.fn()
    api.runEmailAgent.mockResolvedValue({ summary: 'clasificado' })

    renderWithQuery(<AgentsPanel />)
    await waitFor(() => expect(screen.getAllByText('🏷️ Clasificar').length).toBeGreaterThan(0))

    // Click the first Clasificar (email_agent)
    fireEvent.click(screen.getAllByText('🏷️ Clasificar')[0])
    await waitFor(() => expect(api.runEmailAgent).toHaveBeenCalledTimes(1))

    // No dialog should appear
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(api.runEmailAgent).toHaveBeenCalledWith('classify', { confirmed: false })
  })
})

