// Development requests use Vite's same-origin /api proxy. For a separately
// deployed frontend, VITE_API_BASE can point at an explicit API gateway.
const API_BASE = (import.meta.env.VITE_API_BASE || '').replace(/\/$/, '')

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
  signal?: AbortSignal,
  timeoutMs = 120_000
): Promise<T> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest()
    let timedOut = false
    let settled = false
    const settle = (callback: () => void) => {
      if (settled) return
      settled = true
      window.clearTimeout(timeout)
      signal?.removeEventListener('abort', abort)
      callback()
    }
    const abort = () => {
      request.abort()
    }
    const timeout = window.setTimeout(() => {
      timedOut = true
      request.abort()
    }, Math.max(10_000, timeoutMs))
    request.open('POST', `${API_BASE}${path}`)
    if (signal?.aborted) {
      settle(() => reject(new DOMException('上传已中断', 'AbortError')))
      return
    }
    signal?.addEventListener('abort', abort, { once: true })
    request.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(Math.round((event.loaded / event.total) * 100))
    }
    request.onload = () => {
      if (request.status >= 200 && request.status < 300) {
        settle(() => {
          onProgress(100)
          resolve(JSON.parse(request.responseText) as T)
        })
      } else {
        settle(() => reject(new Error(request.responseText || '上传失败')))
      }
    }
    request.onerror = () => {
      settle(() => reject(new Error('上传失败，请检查网络、网关或服务状态')))
    }
    request.onabort = () => {
      settle(() => reject(timedOut ? new Error(`单个文件上传超过 ${Math.round(timeoutMs / 1000)} 秒，已停止以避免任务无限卡住。建议改用 ZIP 上传或检查网关。`) : new DOMException('上传已中断', 'AbortError')))
    }
    request.send(body)
  })
}
