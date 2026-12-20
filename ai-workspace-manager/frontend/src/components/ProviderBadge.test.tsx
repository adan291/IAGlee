import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import ProviderBadge from './ProviderBadge'

describe('ProviderBadge', () => {
  it('renders Google badge by default when no provider is specified', () => {
    render(<ProviderBadge />)

    const badge = screen.getByLabelText('Proveedor: Google')
    expect(badge).toBeInTheDocument()
    expect(badge).toHaveStyle({ color: '#4285F4' })
  })

  it('renders Google badge when provider is "google"', () => {
    render(<ProviderBadge provider="google" />)

    const badge = screen.getByLabelText('Proveedor: Google')
    expect(badge).toBeInTheDocument()
    expect(badge).toHaveAttribute('title', 'Google')
    expect(badge).toHaveStyle({ color: '#4285F4' })
  })

  it('renders Microsoft badge when provider is "microsoft"', () => {
    render(<ProviderBadge provider="microsoft" />)

    const badge = screen.getByLabelText('Proveedor: Microsoft')
    expect(badge).toBeInTheDocument()
    expect(badge).toHaveAttribute('title', 'Microsoft')
    expect(badge).toHaveStyle({ color: '#00A4EF' })
  })

  it('defaults to Google for unknown provider values', () => {
    render(<ProviderBadge provider="unknown" />)

    const badge = screen.getByLabelText('Proveedor: Google')
    expect(badge).toBeInTheDocument()
    expect(badge).toHaveStyle({ color: '#4285F4' })
  })

  it('applies custom className', () => {
    render(<ProviderBadge provider="google" className="custom-class" />)

    const badge = screen.getByLabelText('Proveedor: Google')
    expect(badge).toHaveClass('provider-badge')
    expect(badge).toHaveClass('custom-class')
  })

  it('renders the dot icon character', () => {
    render(<ProviderBadge provider="google" />)

    const badge = screen.getByLabelText('Proveedor: Google')
    expect(badge.textContent).toBe('●')
  })
})
