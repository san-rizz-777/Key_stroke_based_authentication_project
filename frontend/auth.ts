import NextAuth from 'next-auth'
import Credentials from 'next-auth/providers/credentials'
import { backendApiUrl } from '@/lib/server-api'

export const AUTH_SESSION_COOKIE_NAME = '__Secure-authjs.session-token'

const sharedAuthCookieOptions = {
  httpOnly: true,
  sameSite: 'none' as const,
  secure: true,
  path: '/',
  partitioned: true,
}

export const { handlers, auth, signIn, signOut } = NextAuth({
  secret: process.env.AUTH_SECRET,
  providers: [
    Credentials({
      credentials: {
        email: { label: 'Email', type: 'email' },
        password: { label: 'Password', type: 'password' },
      },
      async authorize(credentials) {
        const email = typeof credentials.email === 'string' ? credentials.email.trim().toLowerCase() : ''
        const password = typeof credentials.password === 'string' ? credentials.password : ''
        if (!email || !password) return null

        try {
          const response = await fetch(backendApiUrl('/api/admin/login'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password }),
            cache: 'no-store',
            signal: AbortSignal.timeout(8000),
          })
          if (!response.ok) return null

          const result: unknown = await response.json()
          if (!result || typeof result !== 'object' || !('access_token' in result) || typeof result.access_token !== 'string') return null

          return {
            id: email,
            email,
            name: 'Demo administrator',
            role: 'admin',
            backendAccessToken: result.access_token,
          }
        } catch {
          return null
        }
      },
    }),
  ],
  session: { strategy: 'jwt', maxAge: 60 * 60 },
  jwt: { maxAge: 60 * 60 },
  cookies: {
    sessionToken: {
      name: AUTH_SESSION_COOKIE_NAME,
      options: sharedAuthCookieOptions,
    },
    csrfToken: {
      name: '__Host-authjs.csrf-token',
      options: sharedAuthCookieOptions,
    },
    callbackUrl: {
      name: '__Secure-authjs.callback-url',
      options: {
        sameSite: 'none',
        secure: true,
        path: '/',
        partitioned: true,
      },
    },
  },
  pages: { signIn: '/login' },
  callbacks: {
    async jwt({ token, user }) {
      if (user) {
        token.role = user.role
        token.backendAccessToken = user.backendAccessToken
      }
      return token
    },
    async session({ session, token }) {
      if (session.user) session.user.role = token.role === 'admin' ? 'admin' : undefined
      return session
    },
  },
})
