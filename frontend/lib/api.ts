export type VerifyResponse = {
  distance: number
  accepted: boolean
  threshold: number
}

export type ClassifyResponse = {
  predicted_user: string
  confidence: number
  top_3: string[]
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      credentials: 'same-origin',
      cache: 'no-store',
    })
  } catch {
    throw new Error('Could not reach the app API. Confirm the FastAPI service is running and configured.')
  }

  const data: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = data && typeof data === 'object' && 'detail' in data ? String(data.detail) : `Request failed (${response.status})`
    throw new Error(detail)
  }
  return data as T
}

export function enroll(username: string, samples: number[][]) {
  return postJson<{ username: string; sample_count: number; enrolled: boolean }>('/api/enroll', { username, samples })
}

export function verify(username: string, sample: number[]) {
  return postJson<VerifyResponse>('/api/verify', { username, sample })
}

export function classify(sample: number[]) {
  return postJson<ClassifyResponse>('/api/classify', { sample })
}
