export function esperar(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(new DOMException('aborted', 'AbortError'))
      return
    }
    const timer = window.setTimeout(() => {
      signal.removeEventListener('abort', alAbortar)
      resolve()
    }, ms)
    const alAbortar = () => {
      window.clearTimeout(timer)
      reject(new DOMException('aborted', 'AbortError'))
    }
    signal.addEventListener('abort', alAbortar, { once: true })
  })
}

export function esAbortado(cause: unknown): boolean {
  return cause instanceof DOMException && cause.name === 'AbortError'
}
