import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import OrganizePreviewDialog from './OrganizePreviewDialog'
import ConfirmDialog from './ConfirmDialog'

const plan = {
  dry_run: true,
  count: 3,
  items: [
    { id: 'a', name: 'IMG_1.jpg', mimeType: 'image/jpeg', target_folder: 'Imágenes/2019/Julio', category: 'imagen', date_source: 'captura' },
    { id: 'b', name: 'IMG_2.jpg', mimeType: 'image/jpeg', target_folder: 'Imágenes/2019/Julio', category: 'imagen', date_source: 'subida' },
    { id: 'c', name: 'factura.pdf', mimeType: 'application/pdf', target_folder: 'Documentos/PDFs', category: 'documento' },
  ],
}

function renderDialog(props = {}) {
  const onConfirm = vi.fn()
  const onCancel = vi.fn()
  render(
    <OrganizePreviewDialog
      open plan={plan} loading={false} executing={false}
      onlyMedia={false} onOnlyMediaChange={() => {}}
      onConfirm={onConfirm} onCancel={onCancel} {...props}
    />,
  )
  return { onConfirm, onCancel }
}

describe('OrganizePreviewDialog', () => {
  it('agrupa por carpeta destino y avisa de fotos sin fecha de captura', () => {
    renderDialog()
    expect(screen.getByText('Imágenes/2019/Julio')).toBeTruthy()
    expect(screen.getByText('Documentos/PDFs')).toBeTruthy()
    expect(screen.getByText(/1 foto no tiene fecha/)).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Mover 3 archivos' })).toBeTruthy()
  })

  it('envía los archivos desmarcados como excluidos', () => {
    const { onConfirm } = renderDialog()
    fireEvent.click(screen.getByRole('checkbox', { name: 'Incluir carpeta Documentos/PDFs' }))
    fireEvent.click(screen.getByRole('button', { name: 'Mover 2 archivos' }))
    expect(onConfirm).toHaveBeenCalledWith(['c'])
  })

  it('desactiva el botón si no queda nada seleccionado', () => {
    renderDialog()
    fireEvent.click(screen.getByRole('checkbox', { name: 'Incluir carpeta Documentos/PDFs' }))
    fireEvent.click(screen.getByRole('checkbox', { name: 'Incluir carpeta Imágenes/2019/Julio' }))
    expect(screen.getByRole('button', { name: 'Mover 0 archivos' }).disabled).toBe(true)
  })

  it('Escape cierra el diálogo, salvo mientras se ejecuta', () => {
    const { onCancel } = renderDialog()
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(onCancel).toHaveBeenCalledTimes(1)
  })

  it('no se cierra con Escape durante la ejecución', () => {
    const { onCancel } = renderDialog({ executing: true })
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(onCancel).not.toHaveBeenCalled()
  })
})

describe('ConfirmDialog accesibilidad', () => {
  it('Escape cancela y el foco inicial está en Cancelar', () => {
    const onCancel = vi.fn()
    render(<ConfirmDialog open title="Eliminar" itemCount={1} items={[]} onConfirm={() => {}} onCancel={onCancel} />)
    expect(document.activeElement?.textContent).toContain('Cancelar')
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(onCancel).toHaveBeenCalledTimes(1)
  })
})
