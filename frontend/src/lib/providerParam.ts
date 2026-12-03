import type { ProviderFilterValue } from '../stores/useProviderFilterStore'

/**
 * Convierte el valor del filtro de proveedor a un query parameter string.
 * Cuando es "all", retorna cadena vacía (no se envía parámetro, modo agregación).
 * Cuando es "google" o "microsoft", retorna "&provider=<value>".
 */
export function buildProviderParam(provider: ProviderFilterValue): string {
  if (provider === 'all') return ''
  return `&provider=${encodeURIComponent(provider)}`
}
