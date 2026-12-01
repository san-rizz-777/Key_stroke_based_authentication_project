import type { Metadata } from 'next'
import { redirect } from 'next/navigation'
import { ArrowRight } from 'lucide-react'
import { AppHeader } from '@/components/app-header'
import { LoginForm } from '@/components/login-form'
import { auth } from '@/auth'

export const metadata: Metadata = {
  title: 'Admin Login | Keystroke Secure',
  description: 'Sign in to view the protected 126-class keystroke classification benchmark.',
}

type LoginPageProps = {
  searchParams: Promise<{ callbackUrl?: string | string[] }>
}

export default async function LoginPage({ searchParams }: LoginPageProps) {
  const session = await auth()
  if (session?.user?.role === 'admin') redirect('/admin')

  const params = await searchParams
  const candidate = Array.isArray(params.callbackUrl) ? params.callbackUrl[0] : params.callbackUrl
  const callbackUrl = candidate?.startsWith('/') && !candidate.startsWith('//') ? candidate : '/admin'

  return (
    <main className="app-shell auth-shell">
      <div className="ambient ambient-one" />
      <div className="ambient ambient-two" />
      <AppHeader />
      <div className="login-layout">
        <section className="login-story">
          <div className="eyebrow"><span className="eyebrow-line" />RESTRICTED MODEL OPERATIONS</div>
          <h1>Admin <span>workspace.</span></h1>
          <p>Explore the classification benchmark after a quick sign in. Public verification and impostor demonstrations stay available without an account.</p>
          <p className="access-mode-disclosure">Guest Mode simulates public enrollment. Admin Mode shows the 126-class classification benchmark.</p>
          <a className="why-link" href="/verify">Continue in Guest Mode <ArrowRight size={13} /></a>
        </section>
        <LoginForm callbackUrl={callbackUrl} />
      </div>
    </main>
  )
}
