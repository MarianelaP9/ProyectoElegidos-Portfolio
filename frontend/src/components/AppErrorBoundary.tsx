import { Component, type ErrorInfo, type ReactNode } from 'react'

interface AppErrorBoundaryProps {
  children: ReactNode
}

interface AppErrorBoundaryState {
  hasError: boolean
}

export class AppErrorBoundary extends Component<
  AppErrorBoundaryProps,
  AppErrorBoundaryState
> {
  state: AppErrorBoundaryState = { hasError: false }

  static getDerivedStateFromError(): AppErrorBoundaryState {
    return { hasError: true }
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('Error no controlado en la interfaz:', error, errorInfo)
  }

  private recover = () => {
    this.setState({ hasError: false })
  }

  render() {
    if (this.state.hasError) {
      return (
        <main className="state-page" role="alert">
          <h1>Algo salió mal</h1>
          <p>La vista tuvo un problema. Puedes intentar cargarla nuevamente.</p>
          <button className="state-button" onClick={this.recover} type="button">
            Intentar de nuevo
          </button>
        </main>
      )
    }

    return this.props.children
  }
}
