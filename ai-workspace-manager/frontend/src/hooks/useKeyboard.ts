import { useEffect, useCallback } from 'react'

type KeyMap = Record<string, (e: KeyboardEvent) => void>

/**
 * Hook para manejar atajos de teclado de forma declarativa.
 */
export function useKeyboard(keyMap: KeyMap, enabled = true): void {
  const handler = useCallback(
    (e: KeyboardEvent) => {
      const fn = keyMap[e.key]
      if (fn) {
        e.preventDefault()
        fn(e)
      }
    },
    [keyMap],
  )

  useEffect(() => {
    if (!enabled) return
    document.addEventListener('keydown', handler)
    return () => document.removeEventListener('keydown', handler)
  }, [handler, enabled])
}
