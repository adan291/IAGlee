import { Component, type ErrorInfo, type ReactNode } from 'react'

interface Props {
  children: ReactNode
}

interface State {
  hasError: boolean
  error: Error | null
}

/**
 * Error Boundary para capturar errores de renderizado en componentes hijos.
 * Evita que un error en un panel crashee toda la aplicación.
 */
export default class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props)
    this.state = { hasError: false, error: null }
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error }
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('[ErrorBoundary]', error, errorInfo)
  }

  handleReset = () => {
    this.setState({ hasError: false, error: null })
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="error-boundary">
          <div className="error-boundary-content">
            <span className="error-boundary-icon">⚠️</span>
            <h3>Algo salió mal</h3>
            <p className="error-boundary-message">
              {this.state.error?.message || 'Error inesperado en este panel'}
            </p>
            <button className="btn primary" onClick={this.handleReset}>
              Reintentar
            </button>
          </div>
        </div>
      )
    }

    return this.props.children
  }
}
