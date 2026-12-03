// Feature: workspace-hardening, Property 5: Diálogo de confirmación muestra la cantidad de elementos
// **Validates: Requirements 2.5**

import { describe, it, expect } from 'vitest'
import { render, cleanup } from '@testing-library/react'
import { within } from '@testing-library/dom'
import fc from 'fast-check'
import ConfirmDialog from './ConfirmDialog'

describe('ConfirmDialog — Property 5: Diálogo de confirmación muestra cantidad de elementos', () => {
  it('should display the itemCount in the confirm-count element for any random preview data', () => {
    const itemArb = fc.record({
      id: fc.uuid(),
      name: fc.string({ minLength: 1, maxLength: 50 }),
      reason: fc.constantFrom('spam', 'newsletter', 'duplicado', 'obsoleto'),
    })

    const previewArb = fc.array(itemArb, { minLength: 1, maxLength: 50 }).map(items => ({
      itemCount: items.length,
      items,
    }))

    fc.assert(
      fc.property(previewArb, ({ itemCount, items }) => {
        cleanup()

        const { container } = render(
          <ConfirmDialog
            open={true}
            title="Eliminar"
            itemCount={itemCount}
            items={items}
            onConfirm={() => {}}
            onCancel={() => {}}
          />
        )

        const countEl = within(container).getByTestId('confirm-count')
        expect(countEl.textContent).toContain(String(itemCount))

        cleanup()
      }),
      { numRuns: 100 }
    )
  })
})
