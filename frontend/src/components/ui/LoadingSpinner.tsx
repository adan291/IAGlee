interface LoadingSpinnerProps {
  message?: string
  size?: 'sm' | 'md' | 'lg'
}

export default function LoadingSpinner({ message = 'Cargando...', size = 'md' }: LoadingSpinnerProps) {
  const sizeClass = size === 'sm' ? 'spinner-sm' : size === 'lg' ? 'spinner-lg' : ''

  return (
    <div className="loading" role="status" aria-live="polite">
      <div className={`spinner ${sizeClass}`} />
      {message && <span>{message}</span>}
    </div>
  )
}
