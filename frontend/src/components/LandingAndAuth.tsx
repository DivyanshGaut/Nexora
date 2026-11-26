import React, { useEffect, useMemo, useState } from 'react'
import { api, setStoredToken } from '@/api/client'
import type { User } from '@/types'
import { Icon } from './Icon'

function evaluateLocalPassword(pwd: string, email: string) {
  const localPart = (email || '').split('@')[0]?.toLowerCase() || ''
  const common = new Set([
    'password', 'password123', '12345678', '123456789',
    'qwerty123', 'admin123', 'nexora123', 'welcome123',
  ])
  const checks = {
    min_length: pwd.length >= 8,
    has_upper: /[A-Z]/.test(pwd),
    has_lower: /[a-z]/.test(pwd),
    has_digit: /\d/.test(pwd),
    has_special: /[^A-Za-z0-9]/.test(pwd),
    not_common:
      !common.has(pwd.toLowerCase()) &&
      (!localPart || localPart.length < 3 || !pwd.toLowerCase().includes(localPart)),
  }
  const passed = Object.values(checks).filter(Boolean).length
  const score = Math.round((passed / 6) * 100)
  const label =
    pwd.length >= 12 && passed === 6
      ? 'Very Strong'
      : passed === 6
        ? 'Strong'
        : passed >= 4
          ? 'Fair'
          : 'Weak'
  return { checks, passed, score, label, valid: passed === 6 }
}

const GOOGLE_PRESET_ACCOUNTS = [
  {
    name: 'Divyansh Gupta',
    email: 'divyansh.gupta@gmail.com',
    sub: 'google-oauth2-10948271',
    role: 'Senior Full-Stack Engineer',
  },
  {
    name: 'Priya Sharma',
    email: 'priya.sharma@nexora.ai',
    sub: 'google-oauth2-20481922',
    role: 'Senior NLP & Machine Learning Engineer',
  },
  {
    name: 'Jordan Mercer',
    email: 'jordan.mercer@gmail.com',
    sub: 'google-oauth2-38920144',
    role: 'Lead Product Designer',
  },
]

export function LandingPage({
  onAuthenticated,
}: {
  onAuthenticated: (user: User) => void
}) {
  const [authOpen, setAuthOpen] = useState(false)
  const [mode, setMode] = useState<'login' | 'register' | 'forgot'>('login')
  const [showPassword, setShowPassword] = useState(false)
  const [remember, setRemember] = useState(true)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [infoMsg, setInfoMsg] = useState('')

  // Form states
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [targetRole, setTargetRole] = useState('Senior Product Designer')
  const [resetCode, setResetCode] = useState('')
  const [resetStep, setResetStep] = useState<'request' | 'verify'>('request')

  // Google Sign-In Modal state
  const [googleOpen, setGoogleOpen] = useState(false)
  const [googleCustomName, setGoogleCustomName] = useState('')
  const [googleCustomEmail, setGoogleCustomEmail] = useState('')
  const [googleTargetRole, setGoogleTargetRole] = useState('Senior Product Designer')
  const [googleConfigured, setGoogleConfigured] = useState(false)

  useEffect(() => {
    api
      .health()
      .then((h) => setGoogleConfigured(Boolean(h.google_oauth_client_configured)))
      .catch(() => {})
  }, [])

  const strength = useMemo(
    () => evaluateLocalPassword(password, email),
    [password, email],
  )

  const openAuth = (targetMode: 'login' | 'register' | 'forgot' = 'login') => {
    setMode(targetMode)
    setError('')
    setInfoMsg('')
    setResetStep('request')
    setAuthOpen(true)
  }

  const handleDemoEnter = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await api.auth.demo()
      setStoredToken(res.token, true)
      onAuthenticated(res.user)
    } catch (err: any) {
      setError(err.message || 'Unable to launch demo workspace.')
    } finally {
      setLoading(false)
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setInfoMsg('')

    if (mode === 'forgot') {
      if (resetStep === 'request') {
        if (!email.trim()) {
          setError('Enter your registered email address.')
          return
        }
        setLoading(true)
        try {
          const res = await api.auth.forgotPassword(email.trim())
          setInfoMsg(
            res.dev_reset_code
              ? `${res.message} Verification code: ${res.dev_reset_code}`
              : res.message,
          )
          setResetStep('verify')
        } catch (err: any) {
          setError(err.message || 'Could not initiate reset.')
        } finally {
          setLoading(false)
        }
        return
      } else {
        if (!resetCode.trim() || !strength.valid) {
          setError('Enter the 6-digit code and a strong new password.')
          return
        }
        setLoading(true)
        try {
          const res = await api.auth.resetPassword({
            email: email.trim(),
            code: resetCode.trim(),
            new_password: password,
          })
          setInfoMsg(res.message)
          setMode('login')
          setPassword('')
          setResetCode('')
        } catch (err: any) {
          setError(err.message || 'Password reset failed.')
        } finally {
          setLoading(false)
        }
        return
      }
    }

    if (mode === 'register') {
      if (fullName.trim().length < 2) {
        setError('Please enter your full name (at least 2 characters).')
        return
      }
      if (!email.trim()) {
        setError('Please enter a valid email address.')
        return
      }
      if (!strength.valid) {
        setError('Please satisfy all strong password requirements below.')
        return
      }
      if (password !== confirmPassword) {
        setError('Passwords do not match.')
        return
      }
      setLoading(true)
      try {
        const res = await api.auth.register({
          full_name: fullName.trim(),
          email: email.trim(),
          password,
          target_role: targetRole.trim() || 'Senior Product Designer',
          remember,
        })
        setStoredToken(res.token, remember)
        onAuthenticated(res.user)
      } catch (err: any) {
        setError(err.message || 'Registration failed.')
      } finally {
        setLoading(false)
      }
      return
    }

    // Login
    if (!email.trim() || !password) {
      setError('Please enter both your email address and password.')
      return
    }
    setLoading(true)
    try {
      const res = await api.auth.login({
        email: email.trim(),
        password,
        remember,
      })
      setStoredToken(res.token, remember)
      onAuthenticated(res.user)
    } catch (err: any) {
      setError(err.message || 'Sign in failed.')
    } finally {
      setLoading(false)
    }
  }

  const handleGoogleAccountSelect = async (
    name: string,
    mail: string,
    sub?: string,
    roleHint?: string,
  ) => {
    setError('')
    setLoading(true)
    try {
      const res = await api.auth.google({
        google_profile: {
          name: name.trim(),
          email: mail.trim(),
          sub,
        },
        remember: true,
      })
      if (roleHint && !res.user.target_role) {
        res.user.target_role = roleHint
      }
      setStoredToken(res.token, true)
      setGoogleOpen(false)
      setAuthOpen(false)
      onAuthenticated(res.user)
    } catch (err: any) {
      setError(err.message || 'Google Sign-In failed.')
    } finally {
      setLoading(false)
    }
  }

  const openGoogleSignIn = () => {
    setError('')
    const gisClientId = import.meta.env.VITE_GOOGLE_CLIENT_ID as string | undefined
    if (googleConfigured && gisClientId && (window as any).google?.accounts?.id) {
      ;(window as any).google.accounts.id.initialize({
        client_id: gisClientId,
        callback: async (response: { credential: string }) => {
          try {
            const res = await api.auth.google({ id_token: response.credential, remember: true })
            setStoredToken(res.token, true)
            onAuthenticated(res.user)
          } catch (err: any) {
            setError(err.message || 'Google token verification failed.')
          }
        },
      })
      ;(window as any).google.accounts.id.prompt()
      return
    }
    setGoogleOpen(true)
  }

  return (
    <main className="landing-page">
      <header className="landing-nav">
        <a className="landing-brand" href="#top" aria-label="NEXORA home">
          <span>
            <Icon name="sparkles" size={20} />
          </span>
          <div>
            <strong>NEXORA</strong>
            <small>AI CAREER INTELLIGENCE</small>
          </div>
        </a>
        <nav aria-label="Website navigation">
          <a href="#why">Why NEXORA</a>
          <a href="#platform">Platform</a>
          <a href="#how">How it works</a>
          <a href="#plans">Plans</a>
        </nav>
        <div className="landing-actions">
          <button className="nav-login" onClick={() => openAuth('login')}>
            Sign in
          </button>
          <button className="nav-start" onClick={() => openAuth('register')}>
            Get started <Icon name="arrow" size={15} />
          </button>
        </div>
      </header>

      <section className="landing-hero" id="top">
        <div className="landing-hero-copy">
          <div className="landing-kicker">
            <span />
            NLP Career Intelligence Platform
          </div>
          <h1>
            Build a career that
            <br />
            feels like <em>yours.</em>
          </h1>
          <p>
            NEXORA connects your resume, NLP semantic market intelligence, and
            personalized skill-gap action plans—so you can understand where you
            stand and move forward with clarity.
          </p>
          <div className="hero-actions">
            <button onClick={() => openAuth('register')}>
              Start building your path <Icon name="arrow" />
            </button>
            <button onClick={handleDemoEnter} disabled={loading}>
              <Icon name="grid" /> Explore the live demo
            </button>
          </div>
          <div className="hero-trust">
            <div className="proof-avatars">
              <span>DG</span>
              <span>PS</span>
              <span>AM</span>
            </div>
            <p>
              <strong>Real NLP analysis &amp; persistent career database.</strong>
              Private by design. Sign in with Google or strong password auth.
            </p>
          </div>
        </div>

        <div className="product-window" aria-label="NEXORA product preview">
          <div className="window-top">
            <span className="window-dots">
              <i />
              <i />
              <i />
            </span>
            <span>Career overview</span>
            <div className="window-avatar">NX</div>
          </div>
          <div className="window-body">
            <aside>
              <div className="mini-brand">
                <Icon name="sparkles" />
              </div>
              {[0, 1, 2, 3, 4].map((x) => (
                <i className={x === 0 ? 'active' : ''} key={x} />
              ))}
            </aside>
            <div className="window-content">
              <span>PERSONALIZED INTELLIGENCE</span>
              <h3>Your next move is becoming clearer.</h3>
              <div className="preview-metrics">
                <article>
                  <span>Career readiness</span>
                  <strong>86%</strong>
                  <i>
                    <b style={{ width: '86%' }} />
                  </i>
                </article>
                <article>
                  <span>Resume strength</span>
                  <strong>91</strong>
                  <i>
                    <b style={{ width: '91%' }} />
                  </i>
                </article>
                <article>
                  <span>Strong matches</span>
                  <strong>14</strong>
                  <small>NLP semantic ranked</small>
                </article>
              </div>
              <div className="preview-bottom">
                <article>
                  <span>SKILL GAP ACTION PLAN</span>
                  <h4>Bridge top missing skills</h4>
                  <p>Track milestones &amp; curated courses in Career Intelligence.</p>
                  <button onClick={() => openAuth('login')}>Open workspace</button>
                </article>
                <article>
                  <span>TOP MATCH TODAY</span>
                  <div>
                    <b>L</b>
                    <p>
                      <strong>Senior Product Designer</strong>
                      <small>Linear · Remote</small>
                    </p>
                    <em>96%</em>
                  </div>
                  <div>
                    <b>A</b>
                    <p>
                      <strong>Applied AI / NLP Engineer</strong>
                      <small>Anthropic · Hybrid</small>
                    </p>
                    <em>92%</em>
                  </div>
                </article>
              </div>
            </div>
          </div>
          <div className="window-float float-match">
            <Icon name="target" />
            <div>
              <span>TF-IDF Match</span>
              <strong>96%</strong>
            </div>
          </div>
          <div className="window-float float-ready">
            <Icon name="trend" />
            <div>
              <span>Readiness</span>
              <strong>+12%</strong>
            </div>
          </div>
        </div>
      </section>

      <section className="problem-section" id="why">
        <div className="section-kicker">WHY WE BUILT NEXORA</div>
        <div className="problem-heading">
          <h2>Career growth shouldn’t feel like guesswork.</h2>
          <p>
            Most people make high-stakes career decisions with scattered tools
            and generic advice. NEXORA runs genuine NLP parsing, TextRank
            summarization, and semantic job scoring in one connected workspace.
          </p>
        </div>
        <div className="problem-grid">
          <article>
            <span>01</span>
            <h3>Real NLP Resume Auditing</h3>
            <p>
              Upload PDF, DOCX, or TXT files—or load industry sample resumes—to
              measure ATS compatibility, verb strength, metrics, and readability.
            </p>
          </article>
          <article>
            <span>02</span>
            <h3>Explainable Job Matching</h3>
            <p>
              See exact TF-IDF cosine scores, matched competencies, missing skills,
              and why each role ranks for your experience tier.
            </p>
          </article>
          <article>
            <span>03</span>
            <h3>Actionable Skill Roadmaps</h3>
            <p>
              Identify priority skill gaps, receive tailored paid-course alerts,
              and track progress in your Career Action Plan.
            </p>
          </article>
        </div>
        <div className="vision-statement">
          <span>OUR VISION</span>
          <p>
            Give every professional the clarity and intelligence to build a
            career with intention—not by chance.
          </p>
          <Icon name="sparkles" size={28} />
        </div>
      </section>

      <section className="platform-section" id="platform">
        <div className="section-title-center">
          <span>ONE CONNECTED CAREER WORKSPACE</span>
          <h2>Everything you need to move forward.</h2>
          <p>
            NEXORA turns your resume and target roles into practical NLP insights
            you can execute today.
          </p>
        </div>
        <div className="platform-grid">
          <article className="platform-card featured">
            <div className="platform-icon">
              <Icon name="file" />
            </div>
            <span>AI RESUME STUDIO</span>
            <h3>Build, upload, summarize &amp; compare.</h3>
            <p>
              Create from 6 ATS templates, load 5 realistic sample resumes, run
              TextRank summarization, and export clean PDFs.
            </p>
            <div className="resume-mini">
              <div>
                <b>AM</b>
                <span>
                  <strong>Your Profile</strong>
                  <small>ATS Verified · Live Preview</small>
                </span>
              </div>
              <i />
              <i />
              <i className="short" />
            </div>
          </article>
          <article className="platform-card">
            <div className="platform-icon">
              <Icon name="target" />
            </div>
            <span>JOB INTELLIGENCE</span>
            <h3>Know why a role fits.</h3>
            <p>
              Classify any job description, check resume similarity, and track
              saved roles straight into your Kanban pipeline.
            </p>
            <div className="match-mini">
              <strong>92%</strong>
              <span>Strong semantic match</span>
              <div>
                <i style={{ width: '92%' }} />
              </div>
              <small>9 of 11 priority skills verified</small>
            </div>
          </article>
          <article className="platform-card">
            <div className="platform-icon">
              <Icon name="trend" />
            </div>
            <span>CAREER INTELLIGENCE</span>
            <h3>Close gaps with a real Action Plan.</h3>
            <p>
              Discover missing high-demand skills, get notified of relevant paid
              courses, and track milestones under Skill Gap Analysis.
            </p>
            <div className="path-mini">
              <i className="done" />
              <b />
              <i className="current" />
              <b />
              <i />
              <div>
                <span>Senior</span>
                <span>Staff</span>
                <span>Lead</span>
              </div>
            </div>
          </article>
          <article className="platform-card featured">
            <div className="platform-icon">
              <Icon name="briefcase" />
            </div>
            <span>APPLICATION WORKSPACE</span>
            <h3>Keep momentum without the mess.</h3>
            <p>
              Track every application, interview, follow-up, and offer synced
              live with your Overview Dashboard analytics.
            </p>
            <div className="tracker-mini">
              {['Applied', 'Interview', 'Offer'].map((x, i) => (
                <div key={x}>
                  <i className={`t${i}`} />
                  <span>{x}</span>
                </div>
              ))}
            </div>
          </article>
        </div>
      </section>

      <section className="how-section" id="how">
        <div className="how-copy">
          <span>HOW IT WORKS</span>
          <h2>From uncertainty to a clear next step.</h2>
          <p>
            Start with a sample resume, upload your own PDF/DOCX, or build one
            inside AI Resume Studio.
          </p>
          <button onClick={() => openAuth('register')}>
            Create your workspace <Icon name="arrow" />
          </button>
        </div>
        <div className="how-steps">
          {[
            ['01', 'Sign in securely', 'Use strong password authentication or Google Sign-In. Your profile name & data persist in SQLite.'],
            ['02', 'Upload or load a sample resume', 'Parse PDF, DOCX, or TXT files—or start from 5 curated role sample resumes.'],
            ['03', 'Run NLP audit & job matching', 'Get ATS, verb strength, TextRank summaries, and TF-IDF semantic match explanations.'],
            ['04', 'Execute your Skill Gap Action Plan', 'Add recommended gaps & paid courses to your Action Plan and track completion.'],
          ].map(([n, t, d]) => (
            <article key={n}>
              <b>{n}</b>
              <div>
                <h3>{t}</h3>
                <p>{d}</p>
              </div>
            </article>
          ))}
        </div>
      </section>

      <section className="plans-section" id="plans">
        <div>
          <span>START WITH CLARITY</span>
          <h2>Your next chapter deserves a thoughtful plan.</h2>
          <p>
            Create an account to save your resumes, NLP audits, job tracker,
            and Action Plan—or explore the live demo workspace right away.
          </p>
        </div>
        <div className="plans-actions">
          <button onClick={() => openAuth('register')}>
            Get started free <Icon name="arrow" />
          </button>
          <button onClick={handleDemoEnter}>Explore demo</button>
          <small>Strong PBKDF2 security &amp; Google Sign-In</small>
        </div>
      </section>

      <footer className="landing-footer">
        <a className="landing-brand" href="#top">
          <span>
            <Icon name="sparkles" size={18} />
          </span>
          <div>
            <strong>NEXORA</strong>
            <small>AI CAREER INTELLIGENCE</small>
          </div>
        </a>
        <p>Career clarity powered by transparent NLP.</p>
        <div>
          <a href="#why">Why NEXORA</a>
          <a href="#platform">Platform</a>
          <button onClick={() => openAuth('login')}>Sign in</button>
        </div>
        <small>© 2026 NEXORA. Your career data stays yours.</small>
      </footer>

      {authOpen && (
        <div className="auth-modal-backdrop" onMouseDown={() => setAuthOpen(false)}>
          <section
            className="auth-modal"
            onMouseDown={(event) => event.stopPropagation()}
            role="dialog"
            aria-modal="true"
            aria-labelledby="auth-title"
          >
            <button
              className="auth-close"
              onClick={() => setAuthOpen(false)}
              aria-label="Close sign in"
            >
              <Icon name="close" />
            </button>
            <div className="auth-modal-brand">
              <span>
                <Icon name="sparkles" size={18} />
              </span>
              NEXORA
            </div>
            <span className="login-eyebrow">
              {mode === 'register'
                ? 'CREATE YOUR WORKSPACE'
                : mode === 'forgot'
                  ? 'ACCOUNT RECOVERY'
                  : 'SECURE SIGN IN'}
            </span>
            <h2 id="auth-title">
              {mode === 'register'
                ? 'Create your account'
                : mode === 'forgot'
                  ? 'Reset your password'
                  : 'Sign in to NEXORA'}
            </h2>
            <p>
              {mode === 'register'
                ? 'Your exact name and career progress will sync across your workspace.'
                : mode === 'forgot'
                  ? 'Verify your email with a 6-digit code and set a strong new password.'
                  : 'Continue to your personal career intelligence workspace.'}
            </p>

            {mode !== 'forgot' && (
              <>
                <button
                  className="google-login"
                  type="button"
                  onClick={openGoogleSignIn}
                  disabled={loading}
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true">
                    <path
                      fill="#4285F4"
                      d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z"
                    />
                    <path
                      fill="#34A853"
                      d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z"
                    />
                    <path
                      fill="#FBBC05"
                      d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z"
                    />
                    <path
                      fill="#EA4335"
                      d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z"
                    />
                  </svg>
                  Continue with Google
                </button>
                <div className="login-divider">
                  <span>or continue with email</span>
                </div>
              </>
            )}

            <form onSubmit={handleSubmit}>
              {mode === 'register' && (
                <>
                  <label>
                    Full name
                    <input
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="e.g., Divyansh Gupta"
                      autoComplete="name"
                      required
                    />
                  </label>
                  <label>
                    Target career role
                    <input
                      value={targetRole}
                      onChange={(e) => setTargetRole(e.target.value)}
                      placeholder="e.g., Senior Full-Stack Engineer"
                    />
                  </label>
                </>
              )}

              <label>
                Email address
                <input
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  type="email"
                  placeholder="you@example.com"
                  autoComplete="email"
                  required
                />
              </label>

              {mode === 'forgot' && resetStep === 'verify' && (
                <label>
                  6-digit verification code
                  <input
                    value={resetCode}
                    onChange={(e) => setResetCode(e.target.value)}
                    placeholder="Enter 6-digit code"
                    maxLength={6}
                    required
                  />
                </label>
              )}

              {(mode !== 'forgot' || resetStep === 'verify') && (
                <label>
                  {mode === 'forgot' ? 'New strong password' : 'Password'}
                  <div className="login-password">
                    <input
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      type={showPassword ? 'text' : 'password'}
                      placeholder={
                        mode === 'register' || mode === 'forgot'
                          ? 'Min 8 chars, upper, lower, digit, symbol'
                          : 'Enter your password'
                      }
                      autoComplete={
                        mode === 'register' ? 'new-password' : 'current-password'
                      }
                      required
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((v) => !v)}
                    >
                      {showPassword ? 'Hide' : 'Show'}
                    </button>
                  </div>
                </label>
              )}

              {(mode === 'register' || (mode === 'forgot' && resetStep === 'verify')) &&
                password.length > 0 && (
                  <div className="pwd-strength-box">
                    <div className="pwd-strength-head">
                      <span>Password strength</span>
                      <strong className={`st-${strength.label.toLowerCase().replace(' ', '-')}`}>
                        {strength.label}
                      </strong>
                    </div>
                    <div className="pwd-bar">
                      <i style={{ width: `${strength.score}%` }} />
                    </div>
                    <ul className="pwd-rules">
                      <li className={strength.checks.min_length ? 'ok' : ''}>8+ characters</li>
                      <li className={strength.checks.has_upper ? 'ok' : ''}>Uppercase (A-Z)</li>
                      <li className={strength.checks.has_lower ? 'ok' : ''}>Lowercase (a-z)</li>
                      <li className={strength.checks.has_digit ? 'ok' : ''}>Number (0-9)</li>
                      <li className={strength.checks.has_special ? 'ok' : ''}>Special symbol (!@#)</li>
                      <li className={strength.checks.not_common ? 'ok' : ''}>Not common/email</li>
                    </ul>
                  </div>
                )}

              {mode === 'register' && (
                <label>
                  Confirm password
                  <input
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    type={showPassword ? 'text' : 'password'}
                    placeholder="Re-enter password"
                    autoComplete="new-password"
                    required
                  />
                </label>
              )}

              {mode === 'login' && (
                <div className="login-options">
                  <label>
                    <input
                      type="checkbox"
                      checked={remember}
                      onChange={(e) => setRemember(e.target.checked)}
                    />{' '}
                    Remember me (14 days)
                  </label>
                  <button
                    type="button"
                    onClick={() => openAuth('forgot')}
                  >
                    Forgot password?
                  </button>
                </div>
              )}

              {error && <div className="login-message error">{error}</div>}
              {infoMsg && <div className="login-message success">{infoMsg}</div>}

              <button className="login-submit" type="submit" disabled={loading}>
                {loading
                  ? 'Please wait...'
                  : mode === 'register'
                    ? 'Create strong account'
                    : mode === 'forgot'
                      ? resetStep === 'request'
                        ? 'Send verification code'
                        : 'Confirm password reset'
                      : 'Sign in securely'}
                <Icon name="arrow" size={17} />
              </button>
            </form>

            {mode === 'login' && (
              <div className="seeded-hint">
                <span>Demo account:</span>
                <button
                  type="button"
                  onClick={() => {
                    setEmail('alex.morgan@nexora.ai')
                    setPassword('Nexora@2026!')
                  }}
                >
                  alex.morgan@nexora.ai
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setEmail('priya.sharma@nexora.ai')
                    setPassword('Priya@2026!')
                  }}
                >
                  priya.sharma@nexora.ai
                </button>
              </div>
            )}

            <p className="login-switch">
              {mode === 'register'
                ? 'Already have an account?'
                : mode === 'forgot'
                  ? 'Remembered your password?'
                  : 'New to NEXORA?'}
              <button
                type="button"
                onClick={() => openAuth(mode === 'login' ? 'register' : 'login')}
              >
                {mode === 'login' ? 'Create an account' : 'Sign in'}
              </button>
            </p>
            <small className="login-legal">
              Protected by PBKDF2-SHA256 hashing, rate-limiting &amp; signed JWT sessions.
            </small>
          </section>
        </div>
      )}

      {googleOpen && (
        <div className="auth-modal-backdrop" onMouseDown={() => setGoogleOpen(false)}>
          <section
            className="auth-modal google-picker-modal"
            onMouseDown={(e) => e.stopPropagation()}
            role="dialog"
            aria-modal="true"
            aria-label="Sign in with Google"
          >
            <button
              className="auth-close"
              onClick={() => setGoogleOpen(false)}
              aria-label="Close Google Sign-In"
            >
              <Icon name="close" />
            </button>
            <div className="google-picker-head">
              <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true">
                <path fill="#4285F4" d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z" />
                <path fill="#34A853" d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z" />
                <path fill="#FBBC05" d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z" />
                <path fill="#EA4335" d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z" />
              </svg>
              <div>
                <h3>Choose a Google account</h3>
                <span>to continue to NEXORA</span>
              </div>
            </div>

            <div className="google-account-list">
              {GOOGLE_PRESET_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  className="google-account-row"
                  disabled={loading}
                  onClick={() => handleGoogleAccountSelect(acc.name, acc.email, acc.sub, acc.role)}
                >
                  <span className="ga-avatar">
                    {acc.name
                      .split(' ')
                      .map((p) => p[0])
                      .join('')
                      .slice(0, 2)}
                  </span>
                  <div>
                    <strong>{acc.name}</strong>
                    <small>{acc.email}</small>
                  </div>
                  <Icon name="chevron" size={15} />
                </button>
              ))}
            </div>

            <div className="login-divider">
              <span>or use another Google account</span>
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault()
                if (googleCustomName.trim().length < 2 || !googleCustomEmail.includes('@')) {
                  setError('Enter your Google full name and valid email.')
                  return
                }
                handleGoogleAccountSelect(
                  googleCustomName,
                  googleCustomEmail,
                  undefined,
                  googleTargetRole,
                )
              }}
            >
              <label>
                Google Full Name
                <input
                  value={googleCustomName}
                  onChange={(e) => setGoogleCustomName(e.target.value)}
                  placeholder="Your full name"
                  required
                />
              </label>
              <label>
                Google Email
                <input
                  type="email"
                  value={googleCustomEmail}
                  onChange={(e) => setGoogleCustomEmail(e.target.value)}
                  placeholder="your.name@gmail.com"
                  required
                />
              </label>
              <label>
                Target Role
                <input
                  value={googleTargetRole}
                  onChange={(e) => setGoogleTargetRole(e.target.value)}
                  placeholder="Senior Software Engineer"
                />
              </label>
              {error && <div className="login-message error">{error}</div>}
              <button className="login-submit" type="submit" disabled={loading}>
                {loading ? 'Signing in...' : 'Continue with Google Account'}
                <Icon name="arrow" size={16} />
              </button>
            </form>
          </section>
        </div>
      )}
    </main>
  )
}
