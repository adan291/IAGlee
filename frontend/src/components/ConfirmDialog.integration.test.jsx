/**
 * Test de integración: cancelar el diálogo no dispara API call.
 *
 * Verifica que al hacer click en "Cancelar", se invoca onCancel
 * y NO se invoca onConfirm, garantizando que no se dispara la
 * acción destructiva.
 *
 * Requisito: 2.6
 */
import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import ConfirmDialog from './ConfirmDialog'

describe('ConfirmDialog — Integración: cancelar no dispara API call (Req 2.6)', () => {
  it('al cancelar, se llama onCancel y NO onConfirm', () => {
    const onConfirm = vi.fn()
    const onCancel = vi.fn()

    render(
      <ConfirmDialog
        open={true}
        title="Eliminar correos spam"
        itemCount={3}
        items={[
          { id: '1', name: 'Spam 1', reason: 'spam' },
          { id: '2', name: 'Spam 2', reason: 'spam' },
          { id: '3', name: 'Spam 3', reason: 'spam' },
        ]}
        onConfirm={onConfirm}
        onCancel={onCancel}
      />
    )

    // Click en el botón "Cancelar"
    fireEvent.click(screen.getByText('Cancelar'))

    expect(onCancel).toHaveBeenCalledOnce()
    expect(onConfirm).not.toHaveBeenCalled()
  })

  it('al cancelar via overlay, se llama onCancel y NO onConfirm', () => {
    const onConfirm = vi.fn()
    const onCancel = vi.fn()

    render(
      <ConfirmDialog
        open={true}
        title="Eliminar duplicados"
        itemCount={2}
        items={[
          { id: '1', name: 'Archivo.pdf', reason: 'duplicado' },
          { id: '2', name: 'Archivo (1).pdf', reason: 'duplicado' },
        ]}
        onConfirm={onConfirm}
        onCancel={onCancel}
      />
    )

    // Click en el overlay (el dialog root)
    fireEvent.click(screen.getByRole('dialog'))

    expect(onCancel).toHaveBeenCalledOnce()
    expect(onConfirm).not.toHaveBeenCalled()
  })
})
