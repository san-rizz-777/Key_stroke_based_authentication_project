'use client'

import { useRef, useState, type KeyboardEvent } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import Link from 'next/link'
import { toast } from 'sonner'
import { Activity, ArrowRight, Check, Fingerprint, KeyRound, LockKeyhole, ShieldAlert, ShieldCheck, UserRound, X } from 'lucide-react'
import { AppHeader } from '@/components/app-header'
import { enroll, verify } from '@/lib/api'
import { extract31Features, PASSPHRASE, type KeystrokeEvent } from '@/lib/keystroke'

const ENROLLMENT_GOAL = 20

type VerificationResult = { accepted: boolean; distance: number; threshold: number }

export function VerificationPage() {
  const [mode, setMode] = useState<'enroll' | 'verify'>('verify')
  const [username, setUsername] = useState('olivia@acme.co')
  const [samples, setSamples] = useState<number[][]>([])
  const [enrollmentDone, setEnrollmentDone] = useState(false)
  const [result, setResult] = useState<VerificationResult | null>(null)
  const [working, setWorking] = useState(false)
  const [activity, setActivity] = useState('System ready · waiting for a complete keystroke sample')
  const [signalBars, setSignalBars] = useState<number[]>(Array.from({ length: 54 }, (_, index) => 17 + ((index * 19) % 24)))
  const [holdMs, setHoldMs] = useState<number | null>(null)
  const [flightMs, setFlightMs] = useState<number | null>(null)

  // 1. Use a ref for the input element
  const inputRef = useRef<HTMLInputElement>(null)

  // 2. Use refs for the keystroke capture
  const eventBuffer = useRef<KeystrokeEvent[]>([])
  const activeKeys = useRef(new Map<string, number>())
  const lastDownAt = useRef<number | null>(null)

  function resetCapture() {
    eventBuffer.current = []
    activeKeys.current.clear()
    lastDownAt.current = null
    if (inputRef.current) inputRef.current.value = '' // Clear visual input
  }

  function recordKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    // Ignore modifier keys and auto-repeat
    if (event.nativeEvent.isComposing || event.keyCode === 229 || event.repeat) return
    if (['Shift', 'Control', 'Alt', 'Meta', 'CapsLock', 'Tab', 'Backspace'].includes(event.key)) return

    // Note: We DO NOT preventDefault on Enter here, we let keyup handle it
    const timestamp = performance.now()
    if (activeKeys.current.has(event.key)) return
    activeKeys.current.set(event.key, timestamp)

    eventBuffer.current.push({ type: 'keydown', key: event.key, timestamp })

    if (lastDownAt.current !== null) {
      const interval = timestamp - lastDownAt.current
      setFlightMs(interval)
      setSignalBars((current) => [...current.slice(1), Math.max(9, Math.min(94, 12 + interval * 1.7))])
    }
    lastDownAt.current = timestamp
  }

  function recordKeyUp(event: KeyboardEvent<HTMLInputElement>) {
    if (['Shift', 'Control', 'Alt', 'Meta', 'CapsLock', 'Tab'].includes(event.key)) return

    const downAt = activeKeys.current.get(event.key)
    if (downAt !== undefined) {
      const timestamp = performance.now()
      activeKeys.current.delete(event.key)
      eventBuffer.current.push({ type: 'keyup', key: event.key, timestamp })

      if (timestamp >= downAt) {
        const duration = timestamp - downAt
        setHoldMs(duration)
        setSignalBars((current) => [...current.slice(1), Math.max(8, Math.min(96, 20 + duration * 2.2))])
      }
    }

    if (event.key === 'Enter') {
      event.preventDefault()
      submitAttempt()
    }
  }

  async function uploadEnrollment(sampleSet: number[][]) {
    setWorking(true)
    setActivity('Saving all 20 samples to Neon')
    try {
      const response = await enroll(username.trim(), sampleSet)
      setEnrollmentDone(true)
      setActivity(`Enrollment complete · ${response.sample_count} samples saved for ${response.username}`)
      toast.success('Keystroke profile enrolled successfully.')
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Enrollment could not be saved.'
      setActivity(`Enrollment error · ${message}`)
      toast.error(message)
    } finally {
      setWorking(false)
    }
  }

  function submitAttempt() {
    if (working) return
    if (!username.trim()) {
      setActivity('Enter a username or company ID to continue')
      toast.error('Username is required.')
      return
    }

    // Check the visual value against the passphrase
    const typedValue = inputRef.current?.value.toLowerCase() || ''
    if (typedValue !== PASSPHRASE) {
      resetCapture()
      setResult(null)
      setActivity('Phrase mismatch · capture reset, start again from the beginning')
      console.log(typedValue)
      console.log(PASSPHRASE)
      toast.error('Type the exact phrase, including the period, then press Enter.')
      return
    }

    let features: number[]
    try {
      features = extract31Features(eventBuffer.current)
    } catch (error) {
      setActivity(error instanceof Error ? error.message : 'Could not extract a complete keystroke sample.')
      toast.error('Keystroke sample incomplete. Please try the phrase again.')
      resetCapture()
      return
    }

    // Clear buffers and UI immediately after success
    resetCapture()
    setResult(null)
    setWorking(true)

    if (mode === 'enroll') {
      if (enrollmentDone) {
        setActivity('This profile is enrolled. Start a new enrollment to replace it.')
        setWorking(false)
        return
      }
      const nextSamples = [...samples, features]
      setSamples(nextSamples)
      if (nextSamples.length < ENROLLMENT_GOAL) {
        setActivity(`Sample ${nextSamples.length} of ${ENROLLMENT_GOAL} captured locally`)
        setWorking(false)
        return
      }

      void uploadEnrollment(nextSamples)
      return
    }

    setActivity('Sending measured timing features to the verification API')
    void verify(username.trim(), features)
      .then((response) => {
        setResult({ accepted: response.accepted, distance: response.distance, threshold: response.threshold })
        setActivity('Verification complete · FastAPI response received')
        if (response.accepted) toast.success('Identity verified.')
        else toast.error('Identity was not verified.')
      })
      .catch((error: unknown) => {
        const message = error instanceof Error ? error.message : 'Verification request failed.'
        setActivity(`Verification error · ${message}`)
        toast.error(message)
      })
      .finally(() => setWorking(false))
  }

  function switchMode(next: 'enroll' | 'verify') {
    resetCapture()
    setMode(next)
    setResult(null)
    setActivity(next === 'enroll' ? 'Ready to capture 20 enrollment samples' : 'Ready for a single verification attempt')
  }

  function resetEnrollment() {
    setSamples([])
    setEnrollmentDone(false)
    resetCapture()
    setActivity('New enrollment started · capture 20 samples')
  }

  const progress = Math.min(100, (samples.length / ENROLLMENT_GOAL) * 100)

  return (
    <main className="app-shell">
      <div className="ambient ambient-one" /><div className="ambient ambient-two" />
      <AppHeader />
      <div className="page-wrap">
        <section className="page-heading">
          <div className="breadcrumb"><Link href="/">Workspace</Link><span>/</span><span>Authentication</span><span>/</span><strong>Open-set verification</strong></div>
          <div className="heading-title-row"><div><div className="eyebrow"><span className="eyebrow-line" />BEHAVIORAL BIOMETRICS</div><h1>Open-set <span>Verification</span></h1><p className="hero-subtitle">Establish trust through the timing of a familiar phrase.</p></div><div className="system-status"><span className="status-pulse" /><div><strong>31-feature capture active</strong><small>Timing data only · no typed content sent</small></div></div></div>
        </section>

        <section className="selection-row" aria-label="Authentication systems">
          <Link className="selection-card selection-active" href="/verify"><span className="selection-icon active-icon"><ShieldCheck size={18} /></span><span className="selection-copy"><span className="selection-overline">SYSTEM 01 <span className="online-pill"><span />ACTIVE</span></span><strong>Open-set verification</strong><small>Compare one sample to an enrolled profile</small></span><ArrowRight className="selection-end" size={17} /></Link>
          <Link className="selection-card" href="/admin"><span className="selection-icon muted-icon"><Fingerprint size={17} /></span><span className="selection-copy"><span className="selection-overline">SYSTEM 02 <span className="offline-pill"><span />PREVIEW</span></span><strong>Closed-set identification</strong><small>Explore 126-class classification</small></span><ArrowRight className="selection-end" size={17} /></Link>
        </section>

        <div className="verify-layout">
          <div className="main-column">
            <div className="phrase-alert"><span className="alert-icon"><Activity size={16} /></span><div><strong>Fixed phrase for this model</strong><p>Type <code>{PASSPHRASE}</code> exactly, then press Enter. The browser converts the key events to 31 timings before sending the numeric vector.</p></div></div>
            <section className="panel typing-panel">
              <div className="panel-header"><div><div className="panel-kicker"><span className="live-indicator" />AUTHENTICATION FLOW</div><h2>{mode === 'enroll' ? 'Enroll your typing rhythm' : 'Verify your identity'}</h2><p>{mode === 'enroll' ? 'Build a baseline from 20 independent phrase entries.' : 'Compare a fresh sample against the enrolled profile.'}</p></div></div>
              <div className="mode-switch" role="group" aria-label="Authentication mode"><button onClick={() => switchMode('enroll')} className={mode === 'enroll' ? 'mode-option active-mode' : 'mode-option'}><UserRound size={15} />Enroll <span>20 attempts</span></button><button onClick={() => switchMode('verify')} className={mode === 'verify' ? 'mode-option active-mode' : 'mode-option'}><ShieldCheck size={15} />Verify <span>1 attempt</span></button></div>
              <label className="field-label" htmlFor="username">USERNAME / COMPANY ID</label><div className="input-wrap username-wrap"><UserRound size={16} /><input id="username" value={username} onChange={(event) => setUsername(event.target.value)} autoComplete="username" placeholder="e.g. alex@company.com" readOnly={mode === 'enroll' && samples.length > 0 && !enrollmentDone} /><span className="field-hint">ID</span></div>
              <div className="typing-label-row"><label className="field-label" htmlFor="passphrase">TYPE YOUR PASSPHRASE</label><span className="capture-indicator"><span />CAPTURE ACTIVE</span></div>

              {/* 👇 CHANGED: Uncontrolled Input, using ref instead of value/onChange */}
              <div className="input-wrap phrase-wrap">
                <KeyRound size={17} />
                <input
                  ref={inputRef}
                  id="passphrase"
                  className="phrase-input"
                  onKeyDown={recordKeyDown}
                  onKeyUp={recordKeyUp}
                  placeholder=".tie5Roanl"
                  autoComplete="off"
                  spellCheck={false}
                  aria-describedby="phrase-help"
                  aria-label="Type the fixed phrase to record timing features"
                />
                <span className="enter-key">↵</span>
              </div>

              <div className="input-meta"><span id="phrase-help">Press <kbd>ENTER</kbd> to {mode === 'enroll' ? 'capture sample' : 'verify identity'}</span><span>10 phrase keys + Enter <span className="meta-separator">·</span> 31 features</span></div>
              {mode === 'enroll' && <div className="enrollment-progress"><div className="progress-copy"><span>ENROLLMENT PROGRESS</span><strong>{samples.length}<span> / {ENROLLMENT_GOAL} samples</span></strong></div><div className="progress-track"><motion.div className="progress-fill" animate={{ width: `${progress}%` }} transition={{ duration: 0.35 }} /></div><p>{enrollmentDone ? 'Profile saved. Start over to enroll a new baseline.' : samples.length === ENROLLMENT_GOAL ? 'Uploading all samples to the verification API…' : 'Every entry is measured independently. Raw key events are not persisted.'}</p>{samples.length === ENROLLMENT_GOAL && !enrollmentDone && <button className="reset-enrollment" onClick={() => void uploadEnrollment(samples)} disabled={working}>Retry profile upload</button>}{enrollmentDone && <button className="reset-enrollment" onClick={resetEnrollment} disabled={working}>Start a new enrollment</button>}</div>}
              <div className="activity-line" aria-live="polite"><span className="activity-dot" />{working ? 'Processing · ' : ''}{activity}</div>
              <div className="capture-privacy"><LockKeyhole size={12} />Only the 31 timing features are sent to the API.</div>
            </section>
            <section className="panel attack-panel"><div className="attack-icon"><ShieldAlert size={19} /></div><div className="attack-copy"><div className="attack-heading"><h3>Impostor attack simulation</h3><span className="demo-tag">FIXTURE</span></div><p>Compare a pre-recorded attacker timing profile against the enrolled target through the same API.</p><Link className="text-action" href="/impostor">Open the attack lab <ArrowRight size={14} /></Link></div></section>
            <AnimatePresence>{result && <motion.section className={`result-card ${result.accepted ? 'result-genuine' : 'result-impostor'}`} initial={{ opacity: 0, y: 12, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.24 }} aria-live="polite"><div className="result-status-icon">{result.accepted ? <Check size={18} /> : <X size={18} />}</div><div className="result-title"><strong>{result.accepted ? 'Genuine user' : 'Impostor detected'}</strong><span>FASTAPI MODEL RESPONSE</span></div><div className="result-metrics"><div><small>DISTANCE</small><strong>{result.distance.toFixed(2)}</strong></div><span className="result-divider" /><div><small>THRESHOLD</small><strong>{result.threshold.toFixed(2)}</strong></div></div></motion.section>}</AnimatePresence>
          </div>
          <aside className="side-column">
            <section className="panel signal-panel"><div className="side-title"><div><span className="panel-kicker">LIVE SIGNAL</span><h3>Typing cadence</h3></div><span className="signal-live"><span />LIVE</span></div><div className="waveform" aria-label="Keystroke timing visualizer">{signalBars.map((height, index) => <i key={`${index}-${height}`} style={{ height: `${height}%` }} />)}</div><div className="signal-stats"><div><span>LAST HOLD</span><strong>{holdMs === null ? '—' : holdMs.toFixed(0)} <small>ms</small></strong></div><div><span>LAST DOWN-DOWN</span><strong>{flightMs === null ? '—' : flightMs.toFixed(0)} <small>ms</small></strong></div></div><div className="signal-foot"><span>Bars update from measured key intervals</span><span className="signal-lock"><LockKeyhole size={12} />LOCAL</span></div></section>
            <section className="panel model-panel"><div className="model-header"><span className="model-icon"><Fingerprint size={16} /></span><div><span className="panel-kicker">MODEL STATUS</span><h3>Open-set verifier</h3></div><span className="healthy-dot" /></div><div className="model-divider" /><div className="model-facts"><div><span>Distance metric</span><strong>Scaled Manhattan</strong></div><div><span>Decision threshold</span><strong>68.08</strong></div><div><span>Feature dimensions</span><strong>31 <small>features</small></strong></div><div><span>Enrollment baseline</span><strong>20 <small>samples</small></strong></div></div><div className="model-foot"><Activity size={13} />API endpoint <code>/api/verify</code></div></section>
            <div className="privacy-note"><span className="privacy-shield"><ShieldCheck size={15} /></span><p><strong>Privacy by design</strong><br />The raw phrase stays in the browser; only its timing vector leaves the page.</p></div>
          </aside>
        </div>
        <footer className="page-footer"><span>© 2026 Keystroke Secure</span><span><span className="footer-status" />API-connected prototype</span><Link href="/admin">Admin <ArrowRight size={12} /></Link><Link href="/impostor">Attack lab <ArrowRight size={12} /></Link></footer>
      </div>
    </main>
  )
}