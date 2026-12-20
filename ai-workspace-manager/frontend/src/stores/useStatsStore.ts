import { create } from 'zustand'

interface Stats {
  emails: number
  files: number
  duplicates: number
}

interface StatsStore extends Stats {
  updateStats: (partial: Partial<Stats>) => void
}

export const useStatsStore = create<StatsStore>((set) => ({
  emails: 0,
  files: 0,
  duplicates: 0,

  updateStats: (partial) => set((state) => ({ ...state, ...partial })),
}))
