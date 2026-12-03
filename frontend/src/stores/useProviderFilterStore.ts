import { create } from 'zustand'

/**
 * Tipos de proveedor disponibles para filtrar.
 * "all" = vista agregada (no envía query param), "google" o "microsoft" = vista específica.
 */
export type ProviderFilterValue = 'all' | 'google' | 'microsoft'

interface ProviderFilterStore {
  selectedProvider: ProviderFilterValue
  setSelectedProvider: (provider: ProviderFilterValue) => void
}

export const useProviderFilterStore = create<ProviderFilterStore>((set) => ({
  selectedProvider: 'all',
  setSelectedProvider: (provider) => set({ selectedProvider: provider }),
}))
