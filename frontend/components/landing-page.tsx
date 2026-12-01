import Link from 'next/link'
import { Activity, ArrowDown, ArrowRight, Fingerprint, ScanFace, ShieldCheck, Sparkles, TimerReset } from 'lucide-react'
import { AppHeader } from '@/components/app-header'

const features = [
  { icon: TimerReset, title: 'Passive by design', copy: 'Authenticate through the rhythm of a familiar phrase, without adding another code or device.' },
  { icon: Activity, title: 'Timing, not content', copy: 'The model uses key timing intervals. Characters are evaluated in memory and never sent as a password.' },
  { icon: ShieldCheck, title: 'Open-set decisions', copy: 'Compare a live sample against an enrolled profile and return a transparent distance and threshold.' },
]

export function LandingPage() {
  return (
    <main className="app-shell marketing-shell">
      <div className="ambient ambient-one" />
      <div className="ambient ambient-two" />
      <AppHeader />
      <div className="page-wrap marketing-wrap">
        <section className="marketing-hero">
          <div className="hero-copy">
            <div className="eyebrow"><span className="eyebrow-line" />BEHAVIORAL BIOMETRICS, REIMAGINED</div>
            <h1>Identity lives in <span>your rhythm.</span></h1>
            <p className="marketing-lede">A second signal for a world that keeps asking for passwords. Keystroke dynamics adds a quiet layer of assurance to the way people already work.</p>
            <p className="access-mode-disclosure">Guest Mode simulates public enrollment. Admin Mode shows the 126-class classification benchmark.</p>
            <div className="hero-actions">
              <Link className="primary-link" href="/verify">Explore verification <ArrowRight size={15} /></Link>
              <a className="secondary-link" href="#systems">Explore the systems <ArrowDown size={14} /></a>
            </div>
            <div className="hero-proof"><span className="proof-dot" />31 timing features <i /> 20 enrollment samples <i /> 1 simple phrase</div>
          </div>
          <div className="hero-visual" aria-label="Illustration of a typing rhythm signature">
            <div className="visual-orbit orbit-outer" /><div className="visual-orbit orbit-inner" />
            <div className="visual-core"><Fingerprint size={62} strokeWidth={1.1} /><span className="core-scan" /></div>
            <div className="visual-label label-top"><span className="label-dot" />BEHAVIORAL SIGNAL <strong>LIVE</strong></div>
            <div className="visual-label label-bottom"><span>CADENCE SIGNATURE</span><strong>0.042<span>s</span></strong></div>
            <div className="visual-wave" aria-hidden="true">{[19, 36, 24, 57, 32, 76, 42, 64, 31, 84, 44, 69, 27, 56, 35, 74, 22, 48, 30, 65, 39, 81, 28, 58, 34, 72, 23, 51, 37, 66, 28, 78, 42, 60, 31, 71].map((height, index) => <i key={index} style={{ height: `${height}%` }} />)}</div>
            <span className="visual-coordinate">T 01 / 31</span>
          </div>
        </section>

        <section className="systems-section" id="systems">
          <div className="section-heading"><div><span className="panel-kicker">THE WORKSPACE</span><h2>Choose your system</h2><p>One signal. Two complementary ways to establish identity.</p></div><span className="section-index">01 — 02</span></div>
          <div className="system-grid">
            <Link className="system-tile system-tile-active" href="/verify">
              <span className="system-tile-icon"><ScanFace size={19} /></span><span className="system-index">SYSTEM 01</span><h3>Open-set verification</h3><p>Confirm a claimed identity with an enrolled typing profile. Includes guided enrollment and an explainable distance score.</p><span className="system-tile-footer"><span className="system-live-dot" />READY TO TEST <ArrowRight size={15} /></span>
            </Link>
            <Link className="system-tile" href="/admin">
              <span className="system-tile-icon system-tile-icon-blue"><Fingerprint size={19} /></span><span className="system-index">SYSTEM 02</span><h3>Closed-set identification</h3><p>Explore the 126-user classification workflow and inspect the model’s top predictions and confidence.</p><span className="system-tile-footer"><span className="system-live-dot system-blue-dot" />MODEL PREVIEW <ArrowRight size={15} /></span>
            </Link>
          </div>
        </section>

        <section className="why-section" id="why">
          <div className="why-intro"><span className="panel-kicker">A MORE NATURAL SIGNAL</span><h2>Why behavioral<br /><span>biometrics?</span></h2><p>Passwords prove what you know. Behavioral biometrics adds context around how you use it.</p><Link className="why-link" href="/impostor">See the attack lab <ArrowRight size={14} /></Link></div>
          <div className="why-features">{features.map(({ icon: Icon, title, copy }, index) => <article className="why-feature" key={title}><span className="why-icon"><Icon size={17} /></span><span className="why-number">0{index + 1}</span><div><h3>{title}</h3><p>{copy}</p></div></article>)}</div>
        </section>
        <footer className="page-footer marketing-footer"><span>© 2026 Keystroke Secure</span><span><span className="footer-status" />Prototype environment</span><Link href="/admin">Admin dashboard <ArrowRight size={12} /></Link><span className="footer-build"><Sparkles size={12} />BUILT FOR TRUST</span></footer>
      </div>
    </main>
  )
}
