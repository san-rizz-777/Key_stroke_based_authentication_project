'use client'

import { useState } from 'react'
import Link from 'next/link'
import { Activity, AlertCircle, ArrowRight, ArrowUpRight, Database, Fingerprint, Gauge, RefreshCw, ShieldCheck, UsersRound } from 'lucide-react'
import { AppHeader } from '@/components/app-header'
import { classify, type ClassifyResponse } from '@/lib/api'

const users = [
  { id: 'usr_8f2a…91c4', status: 'Enrolled', verified: 'Just now', eer: '2.4%' },
  { id: 'usr_4d91…0a8b', status: 'Enrolled', verified: '4 min ago', eer: '3.1%' },
  { id: 'usr_c20e…7f31', status: 'Enrolled', verified: '18 min ago', eer: '2.8%' },
  { id: 'usr_1b67…3d02', status: 'Pending', verified: 'Never', eer: '—' },
  { id: 'usr_9a13…bc65', status: 'Enrolled', verified: '1 hr ago', eer: '4.2%' },
]

const CLASSIFICATION_SAMPLE = [
  0.082, 0.064, 0.091, 0.043, 0.107, 0.069, 0.088, 0.051, 0.099, 0.061, 0.047,
  0.095, 0.056, 0.103, 0.072, 0.049, 0.084, 0.039, 0.111, 0.066, 0.044,
  0.079, 0.053, 0.097, 0.058, 0.041, 0.087, 0.071, 0.046, 0.105, 0.062,
]

type ClassificationState = { result: ClassifyResponse } | { loading: true } | { error: string }

export function AdminPage({ isAdmin }: { isAdmin: boolean }) {
  const [classification, setClassification] = useState<ClassificationState | null>(null)

  async function runClassification() {
    setClassification({ loading: true })
    try {
      const response = await classify(CLASSIFICATION_SAMPLE)
      setClassification({ result: response })
    } catch (error) {
      setClassification({ error: error instanceof Error ? error.message : 'Classification is unavailable.' })
    }
  }

  return (
    <main className="app-shell">
      <div className="ambient ambient-one" /><div className="ambient ambient-two" />
      <AppHeader isAdmin={isAdmin} />
      <div className="page-wrap">
        <section className="page-heading"><div className="breadcrumb"><Link href="/">Workspace</Link><span>/</span><span>Operations</span><span>/</span><strong>Admin dashboard</strong></div><div className="heading-title-row"><div><div className="eyebrow"><span className="eyebrow-line" />MODEL OPERATIONS</div><h1>Directory <span>Overview</span></h1><p className="hero-subtitle">Monitor enrollment and inspect the closed-set classification workflow.</p></div><div className="system-status"><span className="status-pulse" /><div><strong>Database schema connected</strong><small>Neon Postgres · profiles & verification log</small></div></div></div></section>
        <div className="admin-metrics"><article className="admin-metric"><span className="admin-metric-icon"><UsersRound size={16} /></span><span>PROFILE DATA</span><strong>126</strong><small>CMU benchmark users</small></article><article className="admin-metric"><span className="admin-metric-icon admin-icon-green"><Fingerprint size={16} /></span><span>FEATURE MODEL</span><strong>31</strong><small>timing dimensions</small></article><article className="admin-metric"><span className="admin-metric-icon admin-icon-blue"><Activity size={16} /></span><span>DECISION METHOD</span><strong>GRU / kNN</strong><small>closed-set classification</small></article><article className="admin-metric"><span className="admin-metric-icon admin-icon-gold"><Gauge size={16} /></span><span>REFERENCE EER</span><strong>3.2%</strong><small>mock benchmark score</small></article></div>
        <section className="panel admin-directory"><div className="directory-header"><div><h3>Identity directory</h3><p>Example directory rows for the dashboard layout.</p></div><span className="mock-label"><Database size={12} />MOCK TABLE DATA</span></div><div className="table-scroll"><table><thead><tr><th>USER ID</th><th>STATUS</th><th>LAST VERIFIED</th><th>EER SCORE</th></tr></thead><tbody>{users.map((user) => <tr key={user.id}><td><code>{user.id}</code></td><td><span className={`enrollment-status ${user.status === 'Enrolled' ? 'is-enrolled' : 'is-pending'}`}><span />{user.status}</span></td><td>{user.verified}</td><td className="attempt-count">{user.eer}</td></tr>)}</tbody></table></div><div className="admin-table-foot"><span>Showing <strong>5</strong> sample records</span><span><span className="footer-status" />Data rows are illustrative</span></div></section>
        <section className="classification-panel"><div className="classification-copy"><span className="panel-kicker"><ShieldCheck size={13} />CLOSED-SET IDENTIFICATION</span><h2>Classify a timing sample</h2><p>This runs the Closed-Set identification model (GRU/kNN) against the 126 CMU users.</p><button className="verify-button classify-button" onClick={() => void runClassification()} disabled={Boolean(classification && 'loading' in classification)}><span className="button-glow" />{classification && 'loading' in classification ? <><RefreshCw size={15} className="spinning-icon" />Classifying sample…</> : <><Activity size={15} />Run 126-Class Classification</>}<ArrowRight size={15} /></button></div>
          {classification && <div className="classification-result" aria-live="polite">{'loading' in classification ? <><span className="classification-loader"><RefreshCw size={16} /></span><span><small>CLASSIFICATION IN PROGRESS</small><strong>Comparing 31 features against 126 profiles</strong><span className="classification-progress"><i /></span></span></> : 'error' in classification ? <><span className="classification-error-icon"><AlertCircle size={17} /></span><span className="classification-main"><small>CLASSIFICATION UNAVAILABLE</small><strong>{classification.error}</strong><Link className="classification-login-link" href="/login">Sign in again <ArrowRight size={12} /></Link></span></> : <><span className="classification-check"><ShieldCheck size={18} /></span><span className="classification-main"><small>PREDICTED USER · FASTAPI</small><strong>{classification.result.predicted_user}</strong><span>Confidence {(classification.result.confidence * 100).toFixed(1)}%</span></span><span className="top-three"><small>TOP 3</small><strong>{classification.result.top_3.join(' · ')}</strong></span></>}</div>}
        </section>
        <div className="admin-note"><span className="admin-note-icon"><Database size={14} /></span><span><strong>Connected storage</strong><small>Keystroke profile aggregates use JSONB in Neon. The user directory above is mock data.</small></span><span className="db-connection"><span />NEON POSTGRES</span></div>
        <footer className="page-footer"><span>© 2026 Keystroke Secure</span><span><span className="footer-status" />Admin workspace</span><Link href="/verify">Open verification <ArrowRight size={12} /></Link><span className="footer-build"><ArrowUpRight size={12} />MODEL v1.0</span></footer>
      </div>
    </main>
  )
}
