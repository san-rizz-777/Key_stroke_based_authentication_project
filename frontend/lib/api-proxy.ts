import { NextResponse } from 'next/server'
import { backendApiUrl } from '@/lib/server-api'

type ProxyOptions = { bearerToken?: string }

export async function proxyApiRequest(request: Request, path: string, options: ProxyOptions = {}) {
  try {
    const headers = new Headers({ 'Content-Type': 'application/json' })
    const forwardedFor = request.headers.get('x-real-ip') ?? request.headers.get('x-forwarded-for')
    if (forwardedFor) headers.set('X-Forwarded-For', forwardedFor)
    if (options.bearerToken) headers.set('Authorization', `Bearer ${options.bearerToken}`)

    const response = await fetch(backendApiUrl(path), {
      method: 'POST',
      headers,
      body: await request.text(),
      cache: 'no-store',
    })
    const body = await response.text()

    return new Response(body, {
      status: response.status,
      headers: { 'Content-Type': response.headers.get('content-type') ?? 'application/json' },
    })
  } catch {
    return NextResponse.json({ detail: 'FastAPI service is unavailable or not configured.' }, { status: 503 })
  }
}
