'use client'

import { useState, type FormEvent } from 'react'
import { signIn } from 'next-auth/react'
import { useRouter } from 'next/navigation'
import { Fingerprint, LoaderCircle, LogIn, ShieldCheck } from 'lucide-react'
import { DEMO_ADMIN_EMAIL, DEMO_ADMIN_PASSWORD } from '@/lib/demo-credentials'

type LoginFormProps = { callbackUrl: string }

export function LoginForm({ callbackUrl }: LoginFormProps) {
  const router = useRouter()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  async function authenticate(loginEmail: string, loginPassword: string) {
    if (pending) return
    setPending(true)
    setError(null)

    try {
      const result = await signIn('credentials', {
        email: loginEmail,
        password: loginPassword,
        redirect: false,
        redirectTo: callbackUrl,
      })

      if (!result?.ok || result.error) {
        setError('Email or password is incorrect. Use the demo credentials to open the benchmark.')
        return
      }

      router.replace(callbackUrl)
      router.refresh()
    } catch {
      setError('Sign-in is temporarily unavailable. Please try again.')
    } finally {
      setPending(false)
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void authenticate(email, password)
  }

  return (
    <section className="login-card" aria-labelledby="login-title">
      <div className="login-card-heading">
        <span className="login-card-icon"><Fingerprint size={18} /></span>
        <div>
          <h2 id="login-title">Admin sign in</h2>
          <p>Sign in to open the synthetic 126-class benchmark.</p>
        </div>
      </div>

      <form className="login-form" onSubmit={handleSubmit}>
        <div className="login-field">
          <label htmlFor="admin-email">Email address</label>
          <input id="admin-email" name="email" type="email" autoComplete="username" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="name@example.com" required />
        </div>
        <div className="login-field">
          <label htmlFor="admin-password">Password</label>
          <input id="admin-password" name="password" type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Enter your password" required />
        </div>
        {error && <p className="login-error" role="alert">{error}</p>}
        <button className="login-submit" type="submit" disabled={pending}>
          {pending ? <LoaderCircle size={15} className="spinning-icon" /> : <LogIn size={15} />}
          {pending ? 'Signing in…' : 'Sign in'}
        </button>
      </form>

      <div className="login-divider">OR TRY THE PUBLIC DEMO</div>
      <button className="demo-login-button" type="button" onClick={() => void authenticate(DEMO_ADMIN_EMAIL, DEMO_ADMIN_PASSWORD)} disabled={pending}>
        {pending ? <LoaderCircle size={15} className="spinning-icon" /> : <ShieldCheck size={15} />}
        Demo Credentials
      </button>
      <p className="demo-credentials"><span>Email</span><code>{DEMO_ADMIN_EMAIL}</code><span>Password</span><code>{DEMO_ADMIN_PASSWORD}</code></p>
      <p className="login-footnote"><ShieldCheck size={13} />This public demo account is limited to the synthetic classification benchmark; guest enrollment and verification remain open.</p>
    </section>
  )
}
