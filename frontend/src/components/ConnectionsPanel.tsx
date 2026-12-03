import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api'
import { useToastStore } from '../stores/useToastStore'
import type { Connection } from '../types'

const PROVIDER_COLORS: Record<string, string> = {
  google: '#4285F4',
  microsoft: '#00A4EF',
  dropbox: '#0061FF',
}

/**
 * Panel de conexiones multi-proveedor.
 * Muestra el estado de cada proveedor de forma independiente con acciones
 * de conectar/desconectar que no afectan a otros proveedores.
 */
export default function ConnectionsPanel() {
  const addToast = useToastStore((s) => s.addToast)
  const queryClient = useQueryClient()
  const [disconnecting, setDisconnecting] = useState<Record<string, boolean>>({})

  const { data: connections = [], isLoading } = useQuery({
    queryKey: ['connections'],
    queryFn: () => api.getConnections(),
  })

  const disconnectMutation = useMutation({
    mutationFn: (providerId: string) => api.disconnectProvider(providerId),
    onSuccess: (_data, providerId) => {
      const provider = connections.find((c: Connection) => c.id === providerId)
      addToast(`${provider?.name || providerId} desconectado`, 'success')
      queryClient.invalidateQueries({ queryKey: ['connections'] })
    },
    onError: (e: Error) => addToast(`Error desconectando: ${e.message}`, 'error'),
    onSettled: (_data, _error, providerId) => {
      setDisconnecting((prev) => ({ ...prev, [providerId]: false }))
    },
  })

  const connect = (provider: Connection) => {
    const loginUrl = `http://localhost:8000${provider.login_url}`
    window.open(loginUrl, '_blank', 'width=600,height=700')
    addToast(`Conectando con ${provider.name}...`, 'info')
    // Poll for connection status after OAuth flow
    setTimeout(() => queryClient.invalidateQueries({ queryKey: ['connections'] }), 5000)
  }

  const disconnect = (provider: Connection) => {
    setDisconnecting((prev) => ({ ...prev, [provider.id]: true }))
    disconnectMutation.mutate(provider.id)
  }

  const reauthenticate = (provider: Connection) => {
    const loginUrl = `http://localhost:8000${provider.login_url}`
    window.open(loginUrl, '_blank', 'width=600,height=700')
    addToast(`Re-autenticando ${provider.name}...`, 'info')
    setTimeout(() => queryClient.invalidateQueries({ queryKey: ['connections'] }), 5000)
  }

  if (isLoading) {
    return <div className="loading"><div className="spinner" />Cargando conexiones...</div>
  }

  return (
    <div>
      <p className="text-sm text-[var(--text-muted)] mb-4">
        Conecta tus cuentas para gestionar email y archivos desde un solo lugar.
        Cada proveedor se gestiona de forma independiente.
      </p>

      <div className="connections-list">
        {connections.map((provider: Connection) => (
          <div
            key={provider.id}
            className="connection-card"
            style={{
              borderColor: provider.connected
                ? provider.requires_reauth
                  ? '#f59e0b'
                  : PROVIDER_COLORS[provider.id] || 'var(--accent)'
                : 'transparent',
            }}
          >
            <div className="connection-info">
              <span className="connection-icon">{provider.icon}</span>
              <div>
                <div className="connection-name">{provider.name}</div>
                <div className="connection-services">{provider.services.join(' • ')}</div>
                {provider.last_verified && provider.connected && !provider.requires_reauth && (
                  <div className="text-xs text-[var(--text-muted)] mt-1">
                    Verificado: {new Date(provider.last_verified).toLocaleString()}
                  </div>
                )}
              </div>
            </div>

            <div className="connection-actions">
              {provider.connected && provider.requires_reauth ? (
                <>
                  <span className="connection-status" style={{ color: '#f59e0b' }}>
                    ⚠️ Re-autenticación requerida
                  </span>
                  <button
                    className="btn sm"
                    style={{ background: '#f59e0b', color: '#fff' }}
                    onClick={() => reauthenticate(provider)}
                  >
                    🔄 Re-autenticar
                  </button>
                  <button
                    className="btn sm danger"
                    onClick={() => disconnect(provider)}
                    disabled={disconnecting[provider.id]}
                  >
                    {disconnecting[provider.id] ? '⏳' : '✕'} Desconectar
                  </button>
                </>
              ) : provider.connected ? (
                <>
                  <span className="connection-status connected">✓ Conectado</span>
                  <button
                    className="btn sm danger"
                    onClick={() => disconnect(provider)}
                    disabled={disconnecting[provider.id]}
                  >
                    {disconnecting[provider.id] ? '⏳' : '✕'} Desconectar
                  </button>
                </>
              ) : (
                <button
                  className="btn primary"
                  onClick={() => connect(provider)}
                  style={{ background: PROVIDER_COLORS[provider.id] || 'var(--accent)' }}
                >
                  Conectar
                </button>
              )}
            </div>
          </div>
        ))}
      </div>

      <div className="connections-hint">
        <strong>💡 Próximamente:</strong> Dropbox, iCloud, Box y más servicios de almacenamiento.
      </div>
    </div>
  )
}
