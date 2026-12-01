import type { DefaultSession } from 'next-auth'

declare module 'next-auth' {
  interface Session {
    user: NonNullable<DefaultSession['user']> & {
      role?: 'admin'
    }
  }

  interface User {
    role?: 'admin'
    backendAccessToken?: string
  }
}

declare module 'next-auth/jwt' {
  interface JWT {
    role?: 'admin'
    backendAccessToken?: string
  }
}
