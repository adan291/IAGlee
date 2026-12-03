import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, beforeEach } from 'vitest'
import ProviderFilter from './ProviderFilter'
import { useProviderFilterStore } from '../stores/useProviderFilterStore'

describe('ProviderFilter', () => {
  beforeEach(() => {
    // Reset store state before each test
    useProviderFilterStore.setState({ selectedProvider: 'all' })
  })

  it('renders three filter options: All, Google, Microsoft', () => {
    render(<ProviderFilter />)

    expect(screen.getByRole('tab', { name: /all/i })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: /google/i })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: /microsoft/i })).toBeInTheDocument()
  })

  it('defaults to "All" selected', () => {
    render(<ProviderFilter />)

    const allTab = screen.getByRole('tab', { name: /all/i })
    expect(allTab).toHaveAttribute('aria-selected', 'true')

    const googleTab = screen.getByRole('tab', { name: /google/i })
    expect(googleTab).toHaveAttribute('aria-selected', 'false')

    const microsoftTab = screen.getByRole('tab', { name: /microsoft/i })
    expect(microsoftTab).toHaveAttribute('aria-selected', 'false')
  })

  it('updates store when Google is clicked', () => {
    render(<ProviderFilter />)

    fireEvent.click(screen.getByRole('tab', { name: /google/i }))

    expect(useProviderFilterStore.getState().selectedProvider).toBe('google')
  })

  it('updates store when Microsoft is clicked', () => {
    render(<ProviderFilter />)

    fireEvent.click(screen.getByRole('tab', { name: /microsoft/i }))

    expect(useProviderFilterStore.getState().selectedProvider).toBe('microsoft')
  })

  it('updates store back to "all" when All is clicked after selecting a provider', () => {
    useProviderFilterStore.setState({ selectedProvider: 'google' })
    render(<ProviderFilter />)

    fireEvent.click(screen.getByRole('tab', { name: /all/i }))

    expect(useProviderFilterStore.getState().selectedProvider).toBe('all')
  })

  it('applies active class to the selected filter button', () => {
    useProviderFilterStore.setState({ selectedProvider: 'microsoft' })
    render(<ProviderFilter />)

    const microsoftTab = screen.getByRole('tab', { name: /microsoft/i })
    expect(microsoftTab).toHaveClass('active')

    const allTab = screen.getByRole('tab', { name: /all/i })
    expect(allTab).not.toHaveClass('active')
  })

  it('has proper tablist role for accessibility', () => {
    render(<ProviderFilter />)

    expect(screen.getByRole('tablist', { name: /provider filter/i })).toBeInTheDocument()
  })
})
