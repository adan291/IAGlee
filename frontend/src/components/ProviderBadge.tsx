/**
 * ProviderBadge - Indicador visual del proveedor de origen para emails y archivos.
 * Muestra un pequeño punto de color con tooltip indicando Google o Microsoft.
 */

interface ProviderBadgeProps {
  provider?: string
  className?: string
}

const PROVIDER_CONFIG = {
  google: { color: '#4285F4', label: 'Google', icon: '●' },
  microsoft: { color: '#00A4EF', label: 'Microsoft', icon: '●' },
} as const

type ProviderKey = keyof typeof PROVIDER_CONFIG

function getConfig(provider?: string) {
  const key = (provider || 'google') as ProviderKey
  return PROVIDER_CONFIG[key] ?? PROVIDER_CONFIG.google
}

export default function ProviderBadge({ provider, className = '' }: ProviderBadgeProps) {
  const config = getConfig(provider)

  return (
    <span
      className={`provider-badge ${className}`}
      title={config.label}
      aria-label={`Proveedor: ${config.label}`}
      style={{
        color: config.color,
        fontSize: '8px',
        lineHeight: 1,
        flexShrink: 0,
      }}
    >
      {config.icon}
    </span>
  )
}
