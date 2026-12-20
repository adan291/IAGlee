import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import ConfirmDialog from './ConfirmDialog'

const sampleItems = [
  { id: '1', name: 'Spam newsletter', reason: 'spam' },
  { id: '2', name: 'Old promo', reason: 'newsletter' },
  { id: '3', name: 'Duplicate.pdf', reason: 'duplicado' },
]

describe('ConfirmDialog', () => {
  it('renders nothing when open is false', () => {
    const { container } = render(
      <ConfirmDialog
        open={false}
        title="Eliminar"
        itemCount={3}
        items={sampleItems}
        onConfirm={() => {}}
        onCancel={() => {}}
      />
    )
    expect(container.innerHTML).toBe('')
  })

  it('renders dialog when open is true', () => {
    render(
      <ConfirmDialog
        open={true}
        title="Eliminar spam"
        itemCount={3}
        items={sampleItems}
        onConfirm={() => {}}
        onCancel={() => {}}
      />
    )
    expect(screen.getByRole('dialog')).toBeTruthy()
    expect(screen.getByText('Eliminar spam')).toBeTruthy()
  })

  it('displays the item count prominently', () => {
    render(
      <ConfirmDialog
        open={true}
        title="Eliminar"
        itemCount={5}
        items={[]}
        onConfirm={() => {}}
        onCancel={() => {}}
      />
    )
    const countEl = screen.getByTestId('confirm-count')
    expect(countEl.textContent).toContain('5')
    expect(countEl.textContent).toContain('elementos')
  })

  it('uses singular when itemCount is 1', () => {
    render(
      <ConfirmDialog
        open={true}
        title="Eliminar"
        itemCount={1}
        items={[{ id: '1', name: 'File.txt', reason: 'duplicado' }]}
        onConfirm={() => {}}
        onCancel={() => {}}
      />
    )
    const countEl = screen.getByTestId('confirm-count')
    expect(countEl.textContent).toContain('1')
    expect(countEl.textContent).not.toContain('elementos')
    expect(countEl.textContent).toContain('elemento')
  })

  it('lists all items with name and reason', () => {
    render(
      <ConfirmDialog
        open={true}
        title="Eliminar"
        itemCount={3}
        items={sampleItems}
        onConfirm={() => {}}
        onCancel={() => {}}
      />
    )
    expect(screen.getByText('Spam newsletter')).toBeTruthy()
    expect(screen.getByText('Old promo')).toBeTruthy()
    expect(screen.getByText('Duplicate.pdf')).toBeTruthy()
    expect(screen.getByText('spam')).toBeTruthy()
    expect(screen.getByText('newsletter')).toBeTruthy()
    expect(screen.getByText('duplicado')).toBeTruthy()
  })

  it('calls onConfirm when Confirmar button is clicked', () => {
    const onConfirm = vi.fn()
    render(
      <ConfirmDialog
        open={true}
        title="Eliminar"
        itemCount={1}
        items={[]}
        onConfirm={onConfirm}
        onCancel={() => {}}
      />
    )
    fireEvent.click(screen.getByText('Confirmar'))
    expect(onConfirm).toHaveBeenCalledOnce()
  })

  it('calls onCancel when Cancelar button is clicked', () => {
    const onCancel = vi.fn()
    render(
      <ConfirmDialog
        open={true}
        title="Eliminar"
        itemCount={1}
        items={[]}
        onConfirm={() => {}}
        onCancel={onCancel}
      />
    )
    fireEvent.click(screen.getByText('Cancelar'))
    expect(onCancel).toHaveBeenCalledOnce()
  })

  it('calls onCancel when clicking the overlay backdrop', () => {
    const onCancel = vi.fn()
    render(
      <ConfirmDialog
        open={true}
        title="Eliminar"
        itemCount={1}
        items={[]}
        onConfirm={() => {}}
        onCancel={onCancel}
      />
    )
    fireEvent.click(screen.getByRole('dialog'))
    expect(onCancel).toHaveBeenCalledOnce()
  })

  it('does not call onCancel when clicking inside the dialog content', () => {
    const onCancel = vi.fn()
    render(
      <ConfirmDialog
        open={true}
        title="Eliminar"
        itemCount={2}
        items={sampleItems.slice(0, 2)}
        onConfirm={() => {}}
        onCancel={onCancel}
      />
    )
    fireEvent.click(screen.getByText('Eliminar'))
    expect(onCancel).not.toHaveBeenCalled()
  })

  it('has proper aria attributes for accessibility', () => {
    render(
      <ConfirmDialog
        open={true}
        title="Confirmar eliminación"
        itemCount={2}
        items={[]}
        onConfirm={() => {}}
        onCancel={() => {}}
      />
    )
    const dialog = screen.getByRole('dialog')
    expect(dialog.getAttribute('aria-modal')).toBe('true')
    expect(dialog.getAttribute('aria-label')).toBe('Confirmar eliminación')
  })

  it('handles empty items array gracefully', () => {
    render(
      <ConfirmDialog
        open={true}
        title="Eliminar"
        itemCount={0}
        items={[]}
        onConfirm={() => {}}
        onCancel={() => {}}
      />
    )
    expect(screen.queryByRole('list')).toBeNull()
  })
})
