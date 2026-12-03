import { useState, useCallback } from 'react'

/**
 * Hook para persistir estado en localStorage con serialización automática.
 */
export function useLocalStorage<T>(key: string, initialValue: T): [T, (value: T | ((prev: T) => T)) => void, () => void] {
  const [storedValue, setStoredValue] = useState<T>(() => {
    try {
      const item = localStorage.getItem(key)
      return item ? (JSON.parse(item) as T) : initialValue
    } catch {
      return initialValue
    }
  })

  const setValue = useCallback(
    (value: T | ((prev: T) => T)) => {
      const valueToStore = value instanceof Function ? value(storedValue) : value
      setStoredValue(valueToStore)
      try {
        localStorage.setItem(key, JSON.stringify(valueToStore))
      } catch (e) {
        console.warn(`Error guardando en localStorage[${key}]:`, e)
      }
    },
    [key, storedValue],
  )

  const removeValue = useCallback(() => {
    setStoredValue(initialValue)
    localStorage.removeItem(key)
  }, [key, initialValue])

  return [storedValue, setValue, removeValue]
}
