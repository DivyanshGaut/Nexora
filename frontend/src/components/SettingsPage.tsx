import React, { useState } from 'react'
import { api } from '@/api/client'
import type { User } from '@/types'
import { Icon } from './Icon'

export function SettingsPage({
  user,
  onUserUpdated,
  onLogout,
  notify,
}: {
  user: User
  onUserUpdated: (user: User) => void
  onLogout: () => void
  notify: (msg: string) => void
}) {
  const [tab, setTab] = useState<'profile' | 'career' | 'notifications' | 'security'>('profile')
  const [fullName, setFullName] = useState(user.full_name)
  const [currentRole, setCurrentRole] = useState(user.current_role)
  const [targetRole, setTargetRole] = useState(user.target_role)
  const [location, setLocation] = useState(user.location)
  const [expYears, setExpYears] = useState(String(user.experience_years || 3))
  const [bio, setBio] = useState(user.bio || '')
  const [prefs, setPrefs] = useState(
    user.preferences || {
      weekly_digest: true,
      job_alerts: true,
      course_notifications: true,
    },
  )
  const [saving, setSaving] = useState(false)

  // Security tab
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')

  const initials = (fullName || user.full_name || 'NX')
    .split(/\s+/)
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase()

  const saveProfile = async (e?: React.FormEvent) => {
    if (e) e.preventDefault()
    setSaving(true)
    try {
      const res = await api.auth.updateProfile({
        full_name: fullName.trim(),
        current_role: currentRole.trim(),
        target_role: targetRole.trim(),
        location: location.trim(),
        experience_years: Number(expYears) || 3,
        bio: bio.trim(),
        preferences: prefs,
      })
      onUserUpdated(res.user)
      notify('Profile & preferences saved')
    } catch (err: any) {
      notify(err.message || 'Could not update profile')
    } finally {
      setSaving(false)
    }
  }

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      const res = await api.auth.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      })
      setCurrentPassword('')
      setNewPassword('')
      notify(res.message)
    } catch (err: any) {
      notify(err.message || 'Could not change password')
    }
  }

  return (
    <div className="page">
      <div className="page-title">
        <div>
          <h1>Settings &amp; Profile</h1>
          <p>Manage your identity, target career preferences, notifications, and account security.</p>
        </div>
        <button className="secondary" onClick={onLogout}>
          <Icon name="logout" size={15} /> Sign out
        </button>
      </div>

      <div className="settings-layout">
        <nav className="settings-nav panel">
          {[
            ['profile', 'Personal profile', 'file'],
            ['career', 'Career preferences', 'target'],
            ['notifications', 'Notifications', 'bell'],
            ['security', 'Security & password', 'shield'],
          ].map(([key, label, icon]) => (
            <button
              key={key}
              className={tab === key ? 'active' : ''}
              onClick={() => setTab(key as any)}
            >
              <Icon name={icon as any} />
              {label}
              <Icon name="chevron" size={14} />
            </button>
          ))}
        </nav>

        <section className="settings-panel panel">
          {tab === 'profile' && (
            <form onSubmit={saveProfile}>
              <h2>Personal profile</h2>
              <p>Your name here is displayed on the Overview Dashboard and across NEXORA.</p>
              <div className="profile-edit">
                <div className="profile-avatar">{initials}</div>
                <div>
                  <strong>{user.full_name}</strong>
                  <span>
                    Signed in via {user.auth_provider === 'google' ? 'Google Sign-In' : 'Email & Password'} · {user.plan}
                  </span>
                </div>
              </div>
              <div className="form-grid">
                <label>
                  Full name
                  <input value={fullName} onChange={(e) => setFullName(e.target.value)} required />
                </label>
                <label>
                  Email address
                  <input value={user.email} disabled style={{ opacity: 0.7 }} />
                </label>
                <label>
                  Current role
                  <input value={currentRole} onChange={(e) => setCurrentRole(e.target.value)} />
                </label>
                <label>
                  Location
                  <input value={location} onChange={(e) => setLocation(e.target.value)} />
                </label>
              </div>
              <label>
                Short career bio
                <input value={bio} onChange={(e) => setBio(e.target.value)} />
              </label>
              <button className="primary" type="submit" disabled={saving}>
                {saving ? 'Saving...' : 'Save changes'}
              </button>
            </form>
          )}

          {tab === 'career' && (
            <form onSubmit={saveProfile}>
              <h2>Career preferences</h2>
              <p>These preferences calibrate NLP job matching, Skill Gap Analysis, and Career Path predictions.</p>
              <div className="form-grid">
                <label>
                  Target role
                  <input value={targetRole} onChange={(e) => setTargetRole(e.target.value)} />
                </label>
                <label>
                  Years of experience
                  <input type="number" step="0.5" min="0" max="40" value={expYears} onChange={(e) => setExpYears(e.target.value)} />
                </label>
              </div>
              <button className="primary" type="submit" disabled={saving}>
                {saving ? 'Saving...' : 'Update career preferences'}
              </button>
            </form>
          )}

          {tab === 'notifications' && (
            <div>
              <h2>System Notifications &amp; Course Alerts</h2>
              <p>Control skill-improvement course notifications and job match digests.</p>
              {[
                { key: 'course_notifications', title: 'Skill-improvement paid course notifications', sub: 'Receive personalized paid course discounts matched to your skill gaps' },
                { key: 'job_alerts', title: 'High-match semantic job alerts', sub: 'Notify when new 80%+ matched roles appear' },
                { key: 'weekly_digest', title: 'Weekly career intelligence digest', sub: 'Summary of ATS improvements and Action Plan progress' },
              ].map((row) => {
                const on = (prefs as any)[row.key] !== false
                return (
                  <div className="toggle-row" key={row.key}>
                    <div>
                      <strong>{row.title}</strong>
                      <span>{row.sub}</span>
                    </div>
                    <button
                      type="button"
                      className={`toggle ${on ? 'on' : ''}`}
                      onClick={() => setPrefs((p) => ({ ...p, [row.key]: !on }))}
                    >
                      <i />
                    </button>
                  </div>
                )
              })}
              <button className="primary" type="button" onClick={() => saveProfile()} disabled={saving}>
                Save notification preferences
              </button>
            </div>
          )}

          {tab === 'security' && (
            <form onSubmit={handleChangePassword}>
              <h2>Security &amp; Password</h2>
              <p>Update your password using NEXORA’s strong security requirements (8+ chars, upper, lower, digit, symbol).</p>
              {user.auth_provider !== 'google' && (
                <label>
                  Current password
                  <input
                    type="password"
                    value={currentPassword}
                    onChange={(e) => setCurrentPassword(e.target.value)}
                    required
                  />
                </label>
              )}
              <label>
                New strong password
                <input
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Min 8 chars, upper, lower, number & symbol"
                  required
                />
              </label>
              <button className="primary" type="submit">
                Update password
              </button>
            </form>
          )}
        </section>
      </div>
    </div>
  )
}
