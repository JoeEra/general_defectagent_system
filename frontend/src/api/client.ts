function defaultApiBase(): string {
  if (typeof window === 'undefined') return ''
  const { protocol, hostname, port } = window.location
  if (port === '5173') return `${protocol}//${hostname}:8080`
  return ''
}

const API_BASE = (import.meta.env.VITE_API_BASE || defaultApiBase()).replace(/\/$/, '')

async function apiError(response: Response): Promise<Error> {
  const text = await response.text()
  try {
    const payload = JSON.parse(text)
    const detail = payload?.detail
    if (Array.isArray(detail)) return new Error(detail.map((item) => item.msg ?? JSON.stringify(item)).join('；'))
    if (typeof detail === 'string') return new Error(detail)
    if (detail) return new Error(JSON.stringify(detail))
  } catch {
    // Fall through to raw response text.
  }
  return new Error(text || `HTTP ${response.status}`)
}

export async function apiGet<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`)
  if (!response.ok) throw await apiError(response)
  return response.json()
}

export async function apiPost<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  })
  if (!response.ok) throw await apiError(response)
  return response.json()
}

export async function apiPut<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  })
  if (!response.ok) throw await apiError(response)
  return response.json()
}

export async function apiDelete<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'DELETE'
  })
  if (!response.ok) throw await apiError(response)
  return response.json()
}

export async function apiPostForm<T>(path: string, body: FormData): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    body
  })
  if (!response.ok) throw await apiError(response)
  return response.json()
}

export function apiPostFormWithProgress<T>(
  path: string,
  body: FormData,
  onProgress: (percent: number) => void,
  signal?: AbortSignal
): Promise<T> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest()
    const abort = () => {
      request.abort()
      reject(new DOMException('上传已中断', 'AbortError'))
    }
    request.open('POST', `${API_BASE}${path}`)
    if (signal?.aborted) return abort()
    signal?.addEventListener('abort', abort, { once: true })
    request.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(Math.round((event.loaded / event.total) * 100))
    }
    request.onload = () => {
      signal?.removeEventListener('abort', abort)
      if (request.status >= 200 && request.status < 300) {
        onProgress(100)
        resolve(JSON.parse(request.responseText) as T)
      } else {
        reject(new Error(request.responseText || '上传失败'))
      }
    }
    request.onerror = () => {
      signal?.removeEventListener('abort', abort)
      reject(new Error('上传失败，请检查网络或服务状态'))
    }
    request.onabort = () => {
      signal?.removeEventListener('abort', abort)
    }
    request.send(body)
  })
}
