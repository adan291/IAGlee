import { useProviderFilterStore, type ProviderFilterValue } from '../stores/useProviderFilterStore'

const FILTER_OPTIONS: { value: ProviderFilterValue; label: string; icon: string }[] = [
  { value: 'all', label: 'All', icon: '🌐' },
  { value: 'google', label: 'Google', icon: '🔵' },
  { value: 'microsoft', label: 'Microsoft', icon: '🟦' },
]

/**
 * Control de filtro por proveedor.
 * Permite seleccionar "All", "Google" o "Microsoft" para filtrar datos en el dashboard.
 * El estado se almacena en Zustand para que otros componentes puedan acceder al filtro activo.
 */
export default function ProviderFilter() {
  const selectedProvider = useProviderFilterStore((s) => s.selectedProvider)
  const setSelectedProvider = useProviderFilterStore((s) => s.setSelectedProvider)

  return (
    <div className="provider-filter" role="tablist" aria-label="Provider filter">
      {FILTER_OPTIONS.map((option) => (
        <button
          key={option.value}
          role="tab"
          aria-selected={selectedProvider === option.value}
          className={`provider-filter-btn ${selectedProvider === option.value ? 'active' : ''}`}
          onClick={() => setSelectedProvider(option.value)}
        >
          <span className="provider-filter-icon">{option.icon}</span>
          <span className="provider-filter-label">{option.label}</span>
        </button>
      ))}
    </div>
  )
}
