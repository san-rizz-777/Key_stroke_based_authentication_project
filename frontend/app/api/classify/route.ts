import { getToken } from 'next-auth/jwt'
import { NextResponse } from 'next/server'
import { AUTH_SESSION_COOKIE_NAME, auth } from '@/auth'
import { proxyApiRequest } from '@/lib/api-proxy'

export const runtime = 'nodejs'

export async function POST(request: Request) {
  const session = await auth()
  if (session?.user?.role !== 'admin') {
    return NextResponse.json({ detail: 'Admin login required.' }, { status: 401 })
  }

  const token = await getToken({
    req: request,
    secret: process.env.AUTH_SECRET,
    cookieName: AUTH_SESSION_COOKIE_NAME,
  })
  const backendAccessToken = token?.backendAccessToken
  if (typeof backendAccessToken !== 'string') {
    return NextResponse.json({ detail: 'Admin session expired. Please sign in again.' }, { status: 401 })
  }

  return proxyApiRequest(request, '/api/classify', { bearerToken: backendAccessToken })
}
