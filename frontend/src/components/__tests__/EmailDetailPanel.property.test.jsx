/**
 * Property-Based Test: Renderizado completo de cabeceras del correo
 * Feature: email-detail-view, Property 1: Renderizado completo de cabeceras del correo
 *
 * Para cualquier dato de correo electrónico con campos `from`, `to`, `date` y `subject`
 * no vacíos, cuando el EmailDetailPanel renderiza ese correo, el DOM resultante debe
 * contener los cuatro valores de cabecera visibles en la sección de cabeceras.
 *
 * **Validates: Requirements 1.1, 1.3, 2.1, 2.2, 2.3, 2.4, 3.1**
 */
import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, waitFor, cleanup, act } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import * as fc from 'fast-check'

// Mock the api module before importing the component
vi.mock('../../api', () => ({
  api: {
    getEmail: vi.fn(),
    runEmailAgent: vi.fn(),
    classifyEmail: vi.fn(),
  }
}))

import { api } from '../../api'
import EmailDetailPanel from '../EmailDetailPanel'

function renderWithQuery(ui) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 }, mutations: { retry: false } },
  })
  return render(<QueryClientProvider client={queryClient}>{ui}</QueryClientProvider>)
}

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

const defaultProps = {
  emails: [],
  classifications: {},
  onClose: vi.fn(),
  onNavigate: vi.fn(),
  onEmailAction: vi.fn(),
  addToast: vi.fn(),
}

// Arbitrary that generates non-empty printable strings (no leading/trailing whitespace issues)
const nonEmptyString = fc.string({ minLength: 1, maxLength: 80 })
  .filter(s => s.trim().length > 0)
  .map(s => s.trim())

describe('Feature: email-detail-view, Property 1: Renderizado completo de cabeceras del correo', () => {
  it('should render all four header values (from, to, date, subject) for any valid email data', async () => {
    await fc.assert(
      fc.asyncProperty(
        nonEmptyString,
        nonEmptyString,
        nonEmptyString,
        nonEmptyString,
        async (from, to, date, subject) => {
          api.getEmail.mockResolvedValue({
            id: 'test-id',
            from,
            to,
            date,
            subject,
            body: 'test body',
            body_html: '',
            labels: [],
          })

          const { getByTestId } = renderWithQuery(<EmailDetailPanel
              emailId="test-id"
              {...defaultProps}
            />
          )

          await waitFor(() => {
            expect(getByTestId('email-headers')).toBeTruthy()
          })

          const subjectEl = getByTestId('email-subject')
          const fromEl = getByTestId('email-from')
          const toEl = getByTestId('email-to')
          const dateEl = getByTestId('email-date')

          expect(subjectEl.textContent).toContain(subject)
          expect(fromEl.textContent).toContain(from)
          expect(toEl.textContent).toContain(to)
          expect(dateEl.textContent).toContain(date)

          cleanup()
        }
      ),
      { numRuns: 100 }
    )
  })
})


/**
 * Property-Based Test: Sanitización HTML elimina contenido peligroso
 * Feature: email-detail-view, Property 2: Sanitización HTML elimina contenido peligroso
 *
 * Para cualquier cadena HTML que contenga etiquetas <script>, <iframe>, <object>,
 * <embed>, <form> o atributos onclick/onerror, después de aplicar la función de
 * sanitización con DOMPurify, la salida no debe contener ninguna de esas etiquetas
 * ni atributos de eventos JavaScript.
 *
 * **Validates: Requirements 3.2**
 */

// Arbitrary: generates random HTML strings containing dangerous tags and event attributes
const dangerousContent = fc.string({ minLength: 0, maxLength: 60 })

const dangerousTagArb = fc.oneof(
  dangerousContent.map(c => `<script>${c}</script>`),
  dangerousContent.map(c => `<iframe src="x">${c}</iframe>`),
  dangerousContent.map(c => `<object data="x">${c}</object>`),
  dangerousContent.map(c => `<embed src="x">`),
  dangerousContent.map(c => `<form action="x">${c}</form>`),
  dangerousContent.map(c => `<div onclick="alert(1)">${c}</div>`),
  dangerousContent.map(c => `<img onerror="alert(1)" src="x">`),
)

const dangerousHtmlArb = fc.array(dangerousTagArb, { minLength: 1, maxLength: 5 })
  .map(parts => parts.join('<p>safe content</p>'))

describe('Feature: email-detail-view, Property 2: Sanitización HTML elimina contenido peligroso', () => {
  it('should not contain any dangerous tags or event attributes after sanitization', async () => {
    await fc.assert(
      fc.asyncProperty(
        dangerousHtmlArb,
        async (dangerousHtml) => {
          api.getEmail.mockResolvedValue({
            id: 'test-id',
            from: 'sender@test.com',
            to: 'recipient@test.com',
            date: '2024-01-15',
            subject: 'Test Subject',
            body: '',
            body_html: dangerousHtml,
            labels: [],
          })

          const { container, getByTestId } = renderWithQuery(<EmailDetailPanel
              emailId="test-id"
              {...defaultProps}
            />
          )

          await waitFor(() => {
            expect(getByTestId('email-body')).toBeTruthy()
          })

          const bodyEl = getByTestId('email-body')

          // Verify no dangerous elements exist in the DOM
          expect(bodyEl.querySelector('script')).toBeNull()
          expect(bodyEl.querySelector('iframe')).toBeNull()
          expect(bodyEl.querySelector('object')).toBeNull()
          expect(bodyEl.querySelector('embed')).toBeNull()
          expect(bodyEl.querySelector('form')).toBeNull()

          // Verify no dangerous event attributes in the innerHTML
          const innerHTML = bodyEl.innerHTML.toLowerCase()
          expect(innerHTML).not.toContain('onclick')
          expect(innerHTML).not.toContain('onerror')

          cleanup()
        }
      ),
      { numRuns: 100 }
    )
  })
})


/**
 * Property-Based Test: Preservación de texto plano
 * Feature: email-detail-view, Property 3: Preservación de texto plano
 *
 * Para cualquier cadena de texto plano no vacía usada como cuerpo del correo,
 * cuando el EmailDetailPanel renderiza un correo sin body_html (solo body),
 * el contenido textual del DOM debe contener la cadena original completa.
 *
 * **Validates: Requirements 3.3**
 */

// Arbitrary: generates non-empty printable text strings (no whitespace-only)
const plainTextArb = fc.string({ minLength: 1, maxLength: 200 })
  .filter(s => s.trim().length > 0)

describe('Feature: email-detail-view, Property 3: Preservación de texto plano', () => {
  it('should preserve the complete plain text body in the DOM when there is no body_html', async () => {
    await fc.assert(
      fc.asyncProperty(
        plainTextArb,
        async (plainText) => {
          api.getEmail.mockResolvedValue({
            id: 'test-id',
            from: 'sender@test.com',
            to: 'recipient@test.com',
            date: '2024-01-15',
            subject: 'Test Subject',
            body: plainText,
            body_html: '',
            labels: [],
          })

          const { getByTestId } = renderWithQuery(<EmailDetailPanel
              emailId="test-id"
              {...defaultProps}
            />
          )

          await waitFor(() => {
            expect(getByTestId('email-body')).toBeTruthy()
          })

          const bodyEl = getByTestId('email-body')
          expect(bodyEl.textContent).toContain(plainText)

          cleanup()
        }
      ),
      { numRuns: 100 }
    )
  })
})


/**
 * Property-Based Test: Visualización de clasificación desde caché
 * Feature: email-detail-view, Property 4: Visualización de clasificación desde caché
 *
 * Para cualquier correo con una clasificación existente en el mapa de clasificaciones
 * (con campo `category` no vacío), cuando el EmailDetailPanel renderiza ese correo,
 * el DOM debe contener un badge con el texto de la categoría correspondiente.
 *
 * **Validates: Requirements 5.1**
 */

// Arbitrary: generates non-empty category strings
const categoryArb = fc.string({ minLength: 1, maxLength: 40 })
  .filter(s => s.trim().length > 0)
  .map(s => s.trim())

describe('Feature: email-detail-view, Property 4: Visualización de clasificación desde caché', () => {
  it('should render a classification badge with the category text when classification exists in cache', async () => {
    await fc.assert(
      fc.asyncProperty(
        categoryArb,
        async (category) => {
          const emailId = 'test-id'

          api.getEmail.mockResolvedValue({
            id: emailId,
            from: 'sender@test.com',
            to: 'recipient@test.com',
            date: '2024-01-15',
            subject: 'Test Subject',
            body: 'test body',
            body_html: '',
            labels: [],
          })

          const classifications = {
            [emailId]: { category, tags: [] },
          }

          const { getByTestId } = renderWithQuery(<EmailDetailPanel
              emailId={emailId}
              {...defaultProps}
              classifications={classifications}
            />
          )

          await waitFor(() => {
            expect(getByTestId('email-headers')).toBeTruthy()
          })

          const badge = getByTestId('classification-badge')
          expect(badge).toBeTruthy()
          expect(badge.textContent).toContain(category)

          cleanup()
        }
      ),
      { numRuns: 100 }
    )
  })
})


/**
 * Property-Based Test: Deshabilitación de botones durante acciones
 * Feature: email-detail-view, Property 5: Deshabilitación de botones durante acciones
 *
 * Para cualquier tipo de acción (archive, delete, classify), cuando esa acción está
 * en estado de carga (actionLoading[tipo] === true), el botón correspondiente en el
 * EmailDetailPanel debe estar deshabilitado (disabled === true).
 *
 * **Validates: Requirements 6.6**
 */

const actionTypeArb = fc.constantFrom('archive', 'delete', 'classify')

describe('Feature: email-detail-view, Property 5: Deshabilitación de botones durante acciones', () => {
  it('should disable the corresponding button when an action is loading', async () => {
    await fc.assert(
      fc.asyncProperty(
        actionTypeArb,
        async (actionType) => {
          // Mock getEmail to resolve with valid data
          api.getEmail.mockResolvedValue({
            id: 'test-id',
            from: 'sender@test.com',
            to: 'recipient@test.com',
            date: '2024-01-15',
            subject: 'Test Subject',
            body: 'test body',
            body_html: '',
            labels: [],
          })

          // Mock the action API calls to return a promise that never resolves,
          // keeping the button in loading/disabled state
          if (actionType === 'archive') {
            api.runEmailAgent.mockReturnValue(new Promise(() => {}))
          } else if (actionType === 'delete') {
            // For delete, window.confirm must return true to proceed
            vi.spyOn(window, 'confirm').mockReturnValue(true)
            api.runEmailAgent.mockReturnValue(new Promise(() => {}))
          } else if (actionType === 'classify') {
            api.classifyEmail.mockReturnValue(new Promise(() => {}))
          }

          const { getByTestId } = renderWithQuery(<EmailDetailPanel
              emailId="test-id"
              {...defaultProps}
            />
          )

          // Wait for email data to load
          await waitFor(() => {
            expect(getByTestId('email-headers')).toBeTruthy()
          })

          const button = getByTestId(`action-${actionType}`)

          // Button should not be disabled before clicking
          expect(button.disabled).toBe(false)

          // Click the button to trigger the action (which never resolves)
          await act(async () => {
            button.click()
          })

          // The button should now be disabled because the action is loading
          expect(button.disabled).toBe(true)

          // Restore window.confirm if it was mocked
          if (actionType === 'delete') {
            window.confirm.mockRestore?.()
          }

          cleanup()
        }
      ),
      { numRuns: 100 }
    )
  })
})


/**
 * Property-Based Test: Navegación por teclado con flechas
 * Feature: email-detail-view, Property 6: Navegación por teclado con flechas
 *
 * Para cualquier lista de correos con longitud ≥ 2 y cualquier índice válido del correo
 * activo, presionar ArrowDown cuando el índice es menor que length - 1 debe navegar al
 * correo siguiente, presionar ArrowUp cuando el índice es mayor que 0 debe navegar al
 * correo anterior, y en los límites (primer o último correo) la navegación debe mantener
 * el correo activo sin cambios.
 *
 * **Validates: Requirements 7.2, 7.3, 7.4, 7.5**
 */
import { fireEvent } from '@testing-library/react'

const emailListArb = fc.integer({ min: 2, max: 10 }).chain(len =>
  fc.tuple(
    fc.array(
      fc.record({
        id: fc.uuid(),
        from: fc.constant('test@test.com'),
        subject: fc.constant('Test'),
        snippet: fc.constant('...'),
        date: fc.constant('2024-01-15'),
      }),
      { minLength: len, maxLength: len }
    ),
    fc.integer({ min: 0, max: len - 1 })
  )
)

describe('Feature: email-detail-view, Property 6: Navegación por teclado con flechas', () => {
  it('should navigate with ArrowDown/ArrowUp and stay at boundaries', async () => {
    await fc.assert(
      fc.asyncProperty(
        emailListArb,
        async ([emails, index]) => {
          const activeEmail = emails[index]

          api.getEmail.mockResolvedValue({
            id: activeEmail.id,
            from: activeEmail.from,
            to: 'recipient@test.com',
            date: activeEmail.date,
            subject: activeEmail.subject,
            body: 'test body',
            body_html: '',
            labels: [],
          })

          const onNavigate = vi.fn()

          const { getByTestId } = renderWithQuery(<EmailDetailPanel
              emailId={activeEmail.id}
              emails={emails}
              classifications={{}}
              onClose={vi.fn()}
              onNavigate={onNavigate}
              onEmailAction={vi.fn()}
              addToast={vi.fn()}
            />
          )

          // Wait for the email to load
          await waitFor(() => {
            expect(getByTestId('email-headers')).toBeTruthy()
          })

          // Test ArrowDown navigation
          if (index < emails.length - 1) {
            onNavigate.mockClear()
            fireEvent.keyDown(document, { key: 'ArrowDown' })
            expect(onNavigate).toHaveBeenCalledWith(emails[index + 1].id)
          } else {
            // At the last position, ArrowDown should NOT navigate
            onNavigate.mockClear()
            fireEvent.keyDown(document, { key: 'ArrowDown' })
            expect(onNavigate).not.toHaveBeenCalled()
          }

          // Test ArrowUp navigation
          if (index > 0) {
            onNavigate.mockClear()
            fireEvent.keyDown(document, { key: 'ArrowUp' })
            expect(onNavigate).toHaveBeenCalledWith(emails[index - 1].id)
          } else {
            // At the first position, ArrowUp should NOT navigate
            onNavigate.mockClear()
            fireEvent.keyDown(document, { key: 'ArrowUp' })
            expect(onNavigate).not.toHaveBeenCalled()
          }

          cleanup()
        }
      ),
      { numRuns: 100 }
    )
  })
})

