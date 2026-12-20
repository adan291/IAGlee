import '@testing-library/jest-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'
import React from 'react'

// Auto-cleanup after each test
afterEach(() => {
  cleanup()
})

// Make QueryClientProvider wrapper available globally for tests
const createTestQueryClient = () =>
  new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: 0 },
      mutations: { retry: false },
    },
  })

// @ts-ignore - global test helper
globalThis.createTestQueryClient = createTestQueryClient
