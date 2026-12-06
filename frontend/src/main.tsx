import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import './App.css'
import './state.css'
import App from './App.tsx'
import { AppErrorBoundary } from './components/AppErrorBoundary'
import { SessionProvider } from './session/SessionContext'
import './ui.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <AppErrorBoundary>
      <SessionProvider>
        <App />
      </SessionProvider>
    </AppErrorBoundary>
  </StrictMode>,
)
