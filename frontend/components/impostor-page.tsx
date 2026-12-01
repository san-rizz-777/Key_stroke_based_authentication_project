'use client'

import { useState } from 'react'
import Link from 'next/link'
import { AnimatePresence, motion } from 'framer-motion'
import { AlertTriangle, ArrowRight, Crosshair, Fingerprint, LockKeyhole, Radio, ShieldAlert, ShieldCheck, Terminal } from 'lucide-react'
import { AppHeader } from '@/components/app-header'
import { verify, type VerifyResponse } from '@/lib/api'

const ATTACKER_SAMPLE = [
  0.0712, 0.0524, 0.0941, 0.0387, 0.1205, 0.0631, 0.0864, 0.0448, 0.1017, 0.0573, 0.0345,
  0.0921, 0.0417, 0.1142, 0.0695, 0.0471, 0.0836, 0.0362, 0.1079, 0.0598, 0.0314,
  0.0762, 0.0485, 0.0993, 0.0546, 0.0391, 0.0897, 0.0628, 0.0432, 0.1116, 0.0519,
]

type AttackResult = VerifyResponse | { error: string }

export function ImpostorPage() {
  const [username, setUsername] = useState('olivia@acme.co')
  const [result, setResult] = useState<AttackResult | null>(null)
  const [loading, setLoading] = useState(false)

  async function launchAttack() {
    if (!username.trim() || loading) return
    setLoading(true)
    setResult(null)
    try {
      const response = await verify(username.trim(), ATTACKER_SAMPLE)
      setResult(response)
    } catch (error) {
      setResult({ error: error instanceof Error ? error.message : 'The verification API could not be reached.' })
    } finally {
      setLoading(false)
    }
  }

  const completed = result && !('error' in result)

  return (
    <main className="app-shell">
      <div className="ambient ambient-one" /><div className="ambient ambient-two" />
      <AppHeader />
      <div className="page-wrap">
        <section className="page-heading"><div className="breadcrumb"><Link href="/">Workspace</Link><span>/</span><span>Simulation</span><span>/</span><strong>Impostor attack lab</strong></div><div className="heading-title-row"><div><div className="eyebrow"><span className="eyebrow-line" />ADVERSARIAL TESTING</div><h1>Impostor <span>Simulation</span></h1><p className="hero-subtitle">Replay an attacker’s pre-recorded timing vector against an enrolled target.</p></div><div className="system-status"><span className="status-pulse" /><div><strong>31-feature fixture ready</strong><small>Attack vector · numeric timings only</small></div></div></div></section>
        <section className="attack-lab-intro"><span className="lab-warning-icon"><AlertTriangle size={17} /></span><div><strong>Controlled simulation</strong><p>This development fixture sends a fixed, synthetic 31-feature sample. It does not capture or store an attacker’s keystrokes.</p></div><span className="lab-tag"><Radio size={12} />SIMULATION</span></section>
        <div className="attack-split">
          <section className="panel profile-panel"><div className="split-kicker"><Fingerprint size={14} />TARGET PROFILE</div><div className="profile-identity"><span className="profile-avatar"><Fingerprint size={25} /></span><div><strong>Olivia Rhye</strong><span>ENROLLED USER</span></div><span className="profile-verified"><ShieldCheck size={14} /></span></div><label className="field-label" htmlFor="target-user">TARGET USERNAME / ID</label><input className="lab-input" id="target-user" value={username} onChange={(event) => setUsername(event.target.value)} placeholder="olivia@acme.co" autoComplete="off" /><div className="profile-facts"><div><span>Profile baseline</span><strong>20 samples</strong></div><div><span>Feature model</span><strong>Scaled Manhattan</strong></div><div><span>Decision threshold</span><strong>68.08</strong></div></div><Link className="profile-link" href="/verify">Manage enrollment <ArrowRight size={13} /></Link></section>
          <section className="panel attacker-panel"><div className="split-kicker"><Crosshair size={14} />ATTACKER SIMULATION</div><div className="attacker-visual" aria-hidden="true"><div className="attacker-grid" /><div className="attacker-center"><ShieldAlert size={35} strokeWidth={1.2} /><span>UNTRUSTED SIGNAL</span></div><div className="attacker-wave">{ATTACKER_SAMPLE.slice(0, 27).map((value, index) => <i key={index} style={{ height: `${Math.max(14, Math.min(96, value * 520))}%` }} />)}</div><span className="attacker-vector-label">FIXTURE / 31-D</span></div><div className="attacker-copy"><strong>Known profile, unfamiliar cadence.</strong><p>Send the synthetic attacker vector to the exact same verification endpoint used by the live flow.</p></div><button className="launch-attack-button" onClick={() => void launchAttack()} disabled={loading || !username.trim()}><span className="button-glow" />{loading ? <><Radio size={16} className="spinning-icon" />Running verification…</> : <><Terminal size={16} />Launch attack simulation</>}<ArrowRight size={15} /></button></section>
        </div>
        <AnimatePresence mode="wait">{result && <motion.section key={'error' in result ? 'error' : result.accepted ? 'accepted' : 'denied'} className={`attack-outcome ${'error' in result ? 'outcome-error' : result.accepted ? 'outcome-accepted' : 'outcome-denied'}`} initial={{ opacity: 0, y: 14, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.28 }} aria-live="polite">{'error' in result ? <><span className="outcome-icon"><AlertTriangle size={18} /></span><div className="outcome-main"><span>API RESPONSE</span><strong>SIMULATION UNAVAILABLE</strong><p>{result.error}</p></div></> : <><span className="outcome-icon">{result.accepted ? <ShieldCheck size={19} /> : <ShieldAlert size={19} />}</span><div className="outcome-main"><span>VERIFICATION RESULT · {result.accepted ? 'THRESHOLD PASSED' : 'THRESHOLD EXCEEDED'}</span><strong>{result.accepted ? 'ACCESS GRANTED' : 'ACCESS DENIED'}</strong><p>{result.accepted ? 'The API accepted this fixture for the selected profile.' : 'The API rejected this attacker fixture against the target profile.'}</p></div><div className="outcome-distance"><span>DISTANCE</span><strong>{result.distance.toFixed(2)}</strong></div><div className="outcome-distance"><span>THRESHOLD</span><strong>{result.threshold.toFixed(2)}</strong></div></>}</motion.section>}</AnimatePresence>
        <footer className="page-footer"><span>© 2026 Keystroke Secure</span><span><span className="footer-status" />Simulation environment</span><Link href="/verify">Return to verification <ArrowRight size={12} /></Link><span className="footer-build"><LockKeyhole size={12} />SYNTHETIC FIXTURE</span></footer>
      </div>
    </main>
  )
}
