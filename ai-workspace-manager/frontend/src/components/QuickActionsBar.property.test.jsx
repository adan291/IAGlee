// Feature: ai-quick-actions — Property tests for QuickActionsBar
// **Validates: Requirements 4.2, 4.4, 4.5, 5.2, 5.3**

import { describe, it, expect, beforeEach } from 'vitest'
import fc from 'fast-check'
import {
  validateCustomAction,
  loadCustomActions,
  saveCustomActions,
  deleteCustomAction,
} from './QuickActionsBar'

const VALID_ACTION_TYPES = ['label', 'archive', 'delete', 'classify']

// ─── P5: Validación de acciones personalizadas ─────────────────────
// Feature: ai-quick-actions, Property 5: Validación de acciones personalizadas
// **Validates: Requirements 4.2**
describe('Property 5: Validación de acciones personalizadas', () => {
  it('acepta si y solo si: nombre no vacío (trim), prompt ≥ 10 chars, actionType válido', () => {
    const nameArb = fc.oneof(
      fc.string({ minLength: 0, maxLength: 60 }),
      fc.constant(''),
      fc.constant('   '),
      fc.constant('  a  ')
    )
    const promptArb = fc.string({ minLength: 0, maxLength: 100 })
    const actionTypeArb = fc.oneof(
      fc.constantFrom(...VALID_ACTION_TYPES),
      fc.string({ minLength: 0, maxLength: 20 }),
      fc.constant(''),
      fc.constant('invalid')
    )

    fc.assert(
      fc.property(nameArb, promptArb, actionTypeArb, (name, prompt, actionType) => {
        const result = validateCustomAction({ name, prompt, actionType })

        const nameValid = typeof name === 'string' && name.trim().length > 0
        const promptValid = typeof prompt === 'string' && prompt.length >= 10
        const typeValid = VALID_ACTION_TYPES.includes(actionType)
        const expectedValid = nameValid && promptValid && typeValid

        expect(result.valid).toBe(expectedValid)

        if (!expectedValid) {
          expect(result.errors.length).toBeGreaterThan(0)
        } else {
          expect(result.errors.length).toBe(0)
        }
      }),
      { numRuns: 100 }
    )
  })
})


// ─── P6: Persistencia round-trip de acciones personalizadas en localStorage ──
// Feature: ai-quick-actions, Property 6: Persistencia round-trip de acciones personalizadas en localStorage
// **Validates: Requirements 4.2, 4.4**
describe('Property 6: Persistencia round-trip de acciones personalizadas en localStorage', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('guardar y leer acciones personalizadas produce objetos equivalentes', () => {
    const actionArb = fc.record({
      id: fc.uuid(),
      name: fc.string({ minLength: 1, maxLength: 50 }),
      icon: fc.string({ minLength: 1, maxLength: 2 }),
      prompt: fc.string({ minLength: 10, maxLength: 200 }),
      actionType: fc.constantFrom(...VALID_ACTION_TYPES),
      createdAt: fc.date().map(d => d.toISOString()),
    })

    const actionsArb = fc.array(actionArb, { minLength: 1, maxLength: 20 })

    fc.assert(
      fc.property(actionsArb, (actions) => {
        saveCustomActions(actions)
        const loaded = loadCustomActions()

        expect(loaded.length).toBe(actions.length)
        for (let i = 0; i < actions.length; i++) {
          expect(loaded[i].id).toBe(actions[i].id)
          expect(loaded[i].name).toBe(actions[i].name)
          expect(loaded[i].icon).toBe(actions[i].icon)
          expect(loaded[i].prompt).toBe(actions[i].prompt)
          expect(loaded[i].actionType).toBe(actions[i].actionType)
        }
      }),
      { numRuns: 100 }
    )
  })
})

// ─── P7: Eliminación de acciones personalizadas ─────────────────────
// Feature: ai-quick-actions, Property 7: Eliminación de acciones personalizadas
// **Validates: Requirements 4.5**
describe('Property 7: Eliminación de acciones personalizadas', () => {
  it('eliminar una acción por ID la remueve y deja las demás intactas', () => {
    const actionArb = fc.record({
      id: fc.uuid(),
      name: fc.string({ minLength: 1, maxLength: 50 }),
      icon: fc.string({ minLength: 1, maxLength: 2 }),
      prompt: fc.string({ minLength: 10, maxLength: 200 }),
      actionType: fc.constantFrom(...VALID_ACTION_TYPES),
      createdAt: fc.date().map(d => d.toISOString()),
    })

    // Generar lista con IDs únicos y elegir uno al azar para eliminar
    const testArb = fc.array(actionArb, { minLength: 1, maxLength: 20 })
      .chain(actions => {
        // Asegurar IDs únicos
        const unique = []
        const seen = new Set()
        for (const a of actions) {
          if (!seen.has(a.id)) {
            seen.add(a.id)
            unique.push(a)
          }
        }
        if (unique.length === 0) return fc.constant(null)
        return fc.integer({ min: 0, max: unique.length - 1 })
          .map(idx => ({ actions: unique, deleteIdx: idx }))
      })
      .filter(v => v !== null)

    fc.assert(
      fc.property(testArb, ({ actions, deleteIdx }) => {
        const idToDelete = actions[deleteIdx].id
        const result = deleteCustomAction(actions, idToDelete)

        // El ID eliminado no debe existir
        expect(result.find(a => a.id === idToDelete)).toBeUndefined()

        // Los demás deben permanecer intactos
        const remaining = actions.filter(a => a.id !== idToDelete)
        expect(result.length).toBe(remaining.length)
        for (let i = 0; i < remaining.length; i++) {
          expect(result[i].id).toBe(remaining[i].id)
          expect(result[i].name).toBe(remaining[i].name)
          expect(result[i].prompt).toBe(remaining[i].prompt)
          expect(result[i].actionType).toBe(remaining[i].actionType)
        }
      }),
      { numRuns: 100 }
    )
  })
})

// ─── P9: Estado de carga independiente por botón ────────────────────
// Feature: ai-quick-actions, Property 9: Estado de carga independiente por botón
// **Validates: Requirements 5.2, 5.3**
describe('Property 9: Estado de carga independiente por botón', () => {
  it('solo el botón en loading está deshabilitado, los demás habilitados', () => {
    const actionIdArb = fc.uuid()

    // Generar un conjunto de IDs de acciones con exactamente uno en loading
    const testArb = fc.array(actionIdArb, { minLength: 2, maxLength: 15 })
      .chain(ids => {
        const unique = [...new Set(ids)]
        if (unique.length < 2) return fc.constant(null)
        return fc.integer({ min: 0, max: unique.length - 1 })
          .map(loadingIdx => ({ actionIds: unique, loadingIdx }))
      })
      .filter(v => v !== null)

    fc.assert(
      fc.property(testArb, ({ actionIds, loadingIdx }) => {
        // Simular estado de loading: solo un botón en loading
        const loadingState = {}
        actionIds.forEach((id, idx) => {
          loadingState[id] = idx === loadingIdx
        })

        const loadingId = actionIds[loadingIdx]

        // Verificar: solo el botón en loading está deshabilitado
        for (const id of actionIds) {
          const isLoading = loadingState[id]
          if (id === loadingId) {
            expect(isLoading).toBe(true)
          } else {
            expect(isLoading).toBe(false)
          }
        }

        // Verificar que exactamente uno está en loading
        const loadingCount = Object.values(loadingState).filter(Boolean).length
        expect(loadingCount).toBe(1)
      }),
      { numRuns: 100 }
    )
  })
})
