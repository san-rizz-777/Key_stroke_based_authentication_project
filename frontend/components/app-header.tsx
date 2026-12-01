'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { signOut } from 'next-auth/react'
import { Fingerprint, LogOut } from 'lucide-react'

const navigation = [
  { href: '/', label: 'Overview' },
  { href: '/verify', label: 'Verification' },
  { href: '/impostor', label: 'Attack lab' },
  { href: '/admin', label: 'Admin' },
]

export function AppHeader({ isAdmin = false }: { isAdmin?: boolean }) {
  const pathname = usePathname()

  return (
    <header className="topbar site-topbar">
      <Link className="brand" href="/" aria-label="Keystroke Secure home">
        <span className="brand-mark"><Fingerprint size={19} strokeWidth={1.7} /></span>
        <span>keystroke<span className="brand-muted">.secure</span></span>
      </Link>
      <nav className="global-nav" aria-label="Main navigation">
        {navigation.map(({ href, label }) => {
          const destination = label === 'Admin' && !isAdmin ? '/login' : href
          return (
            <Link key={href} href={destination} aria-current={pathname === href ? 'page' : undefined} className={pathname === href ? 'global-nav-link active' : 'global-nav-link'}>
              {label}
            </Link>
          )
        })}
      </nav>
      <div className="header-right">
        <span className={`header-mode ${isAdmin ? 'is-admin' : ''}`} aria-label={`Current access mode: ${isAdmin ? 'Admin Mode' : 'Guest Mode'}`}>
          <span />{isAdmin ? 'Admin Mode' : 'Guest Mode'}
        </span>
        {isAdmin && <button className="header-logout" type="button" onClick={() => void signOut({ redirectTo: '/' })} aria-label="Sign out"><LogOut size={14} /></button>}
      </div>
    </header>
  )
}
