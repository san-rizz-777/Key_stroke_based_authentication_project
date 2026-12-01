export function backendApiUrl(path: string): string {
  const configuredUrl = process.env.KEYSTROKE_API_URL ?? process.env.NEXT_PUBLIC_API_URL
  const baseUrl = configuredUrl?.trim() || (process.env.NODE_ENV === 'development' ? 'http://127.0.0.1:8000' : '')

  if (!baseUrl) throw new Error('KEYSTROKE_API_URL must be configured to reach the FastAPI backend.')
  return `${baseUrl.replace(/\/+$/, '')}${path}`
}
