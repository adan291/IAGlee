import { create } from 'zustand'
import { api } from '../api'
import type { AIStatus } from '../types'

interface AuthStore {
  connected: boolean
  checking: boolean
  aiStatus: AIStatus | null
  checkAuth: () => Promise<void>
  setConnected: (value: boolean) => void
  setAiStatus: (status: AIStatus) => void
  resetAI: () => Promise<string>
}

export const useAuthStore = create<AuthStore>((set) => ({
  connected: false,
  checking: true,
  aiStatus: null,

  checkAuth: async () => {
    set({ checking: true })
    try {
      const connections = await api.getConnections()
      const anyConnected = connections.some((c) => c.connected)
      set({ connected: anyConnected })
      if (anyConnected) {
        try {
          const status = await api.getAIStatus()
          set({ aiStatus: status })
        } catch {
          // AI status is optional
        }
      }
    } catch {
      set({ connected: false })
    } finally {
      set({ checking: false })
    }
  },

  setConnected: (value) => set({ connected: value }),
  setAiStatus: (status) => set({ aiStatus: status }),

  resetAI: async () => {
    const data = await api.resetAIProvider()
    set((state) => ({
      aiStatus: state.aiStatus ? { ...state.aiStatus, active_provider: data.provider } : null,
    }))
    return data.provider
  },
}))
