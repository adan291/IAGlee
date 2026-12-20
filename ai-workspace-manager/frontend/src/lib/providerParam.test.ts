import { describe, it, expect } from 'vitest'
import { buildProviderParam } from './providerParam'

describe('buildProviderParam', () => {
  it('returns empty string for "all" (aggregation mode)', () => {
    expect(buildProviderParam('all')).toBe('')
  })

  it('returns provider query param for "google"', () => {
    expect(buildProviderParam('google')).toBe('&provider=google')
  })

  it('returns provider query param for "microsoft"', () => {
    expect(buildProviderParam('microsoft')).toBe('&provider=microsoft')
  })
})
