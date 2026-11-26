import React, { useEffect, useState } from 'react'
import { api } from '@/api/client'
import type { ApplicationItem } from '@/types'
import { Icon, StatusPill } from './Icon'

const STAGES: ApplicationItem['status'][] = ['Wishlist', 'Applied', 'Screening', 'Interview', 'Offer']

export function TrackerPage({
  notify,
  onChanged,
}: {
  notify: (msg: string) => void
  onChanged?: () => void
}) {
  const [apps, setApps] = useState<ApplicationItem[]>([])
  const [modalOpen, setModalOpen] = useState(false)
  const [company, setCompany] = useState('')
  const [role, setRole] = useState('')
  const [status, setStatus] = useState<ApplicationItem['status']>('Applied')
  const [notes, setNotes] = useState('')
  const [nextStep, setNextStep] = useState('Follow up in 5 days')

  const loadApps = async () => {
    try {
      const res = await api.applications.list()
      setApps(res.applications)
    } catch (err: any) {
      notify(err.message || 'Could not load applications')
    }
  }

  useEffect(() => {
    loadApps()
  }, [])

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!company.trim() || !role.trim()) return
    try {
      const res = await api.applications.create({
        company: company.trim(),
        role: role.trim(),
        status,
        notes: notes.trim(),
        next_step: nextStep.trim(),
        match_score: 86,
      })
      setApps((prev) => [res.application, ...prev])
      setModalOpen(false)
      setCompany('')
      setRole('')
      setNotes('')
      notify(`Added ${res.application.company} — ${res.application.role}`)
      onChanged?.()
    } catch (err: any) {
      notify(err.message || 'Could not add application')
    }
  }

  const moveStage = async (id: number, nextStatus: ApplicationItem['status']) => {
    try {
      const res = await api.applications.update(id, { status: nextStatus })
      setApps((prev) => prev.map((a) => (a.id === id ? res.application : a)))
      notify(`Moved to ${nextStatus}`)
      onChanged?.()
    } catch (err: any) {
      notify(err.message || 'Update failed')
    }
  }

  const deleteApp = async (id: number) => {
    try {
      await api.applications.delete(id)
      setApps((prev) => prev.filter((a) => a.id !== id))
      notify('Application deleted')
      onChanged?.()
    } catch (err: any) {
      notify(err.message || 'Delete failed')
    }
  }

  const countBy = (st: ApplicationItem['status']) => apps.filter((a) => a.status === st).length

  return (
    <div className="page">
      <div className="page-title">
        <div>
          <StatusPill text="SQLite Persisted Kanban" />
          <h1>Application Tracker</h1>
          <p>Track applications, interviews, and offers synced with your Overview Dashboard.</p>
        </div>
        <button className="primary" onClick={() => setModalOpen(true)}>
          <Icon name="plus" /> Add application
        </button>
      </div>

      <section className="tracker-stats">
        {[
          [String(apps.length), 'Total applications'],
          [String(countBy('Applied') + countBy('Screening')), 'In progress'],
          [String(countBy('Interview')), 'Interviews'],
          [String(countBy('Offer')), 'Offers'],
        ].map((x) => (
          <div className="panel" key={x[1]}>
            <strong>{x[0]}</strong>
            <span>{x[1]}</span>
          </div>
        ))}
      </section>

      <section className="kanban" style={{ gridTemplateColumns: 'repeat(5, 1fr)' }}>
        {STAGES.map((stage, i) => {
          const items = apps.filter((a) => a.status === stage)
          return (
            <div className="kanban-col" key={stage}>
              <div className="kanban-head">
                <span>
                  <i className={`stage s${i % 4}`} />
                  {stage}
                </span>
                <b>{items.length}</b>
              </div>
              {items.map((app) => (
                <article className="panel" key={app.id}>
                  <span>{app.match_score}% match</span>
                  <h3>{app.role}</h3>
                  <p>{app.company}</p>
                  {app.notes && <small className="kanban-note">{app.notes}</small>}
                  <div className="kanban-card-foot">
                    <select
                      value={app.status}
                      aria-label="Move application stage"
                      onChange={(e) => moveStage(app.id, e.target.value as ApplicationItem['status'])}
                    >
                      {STAGES.map((st) => (
                        <option key={st} value={st}>
                          {st}
                        </option>
                      ))}
                    </select>
                    <button type="button" onClick={() => deleteApp(app.id)} title="Remove">
                      <Icon name="trash" size={13} />
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )
        })}
      </section>

      {modalOpen && (
        <div className="auth-modal-backdrop" onMouseDown={() => setModalOpen(false)}>
          <section className="auth-modal" onMouseDown={(e) => e.stopPropagation()} role="dialog">
            <button className="auth-close" onClick={() => setModalOpen(false)}>
              <Icon name="close" />
            </button>
            <span className="login-eyebrow">NEW APPLICATION</span>
            <h2>Add application</h2>
            <p>Log a role to track across your pipeline.</p>
            <form onSubmit={handleAdd}>
              <label>
                Company
                <input value={company} onChange={(e) => setCompany(e.target.value)} placeholder="e.g., Linear" required />
              </label>
              <label>
                Role
                <input value={role} onChange={(e) => setRole(e.target.value)} placeholder="e.g., Senior Product Designer" required />
              </label>
              <label>
                Stage
                <select
                  value={status}
                  onChange={(e) => setStatus(e.target.value as ApplicationItem['status'])}
                  style={{ width: '100%', height: 42, borderRadius: 10, border: '1px solid #DDE6ED', padding: '0 10px', marginTop: 6 }}
                >
                  {STAGES.map((st) => (
                    <option key={st} value={st}>
                      {st}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Next step
                <input value={nextStep} onChange={(e) => setNextStep(e.target.value)} />
              </label>
              <label>
                Notes
                <input value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Referral, interview focus..." />
              </label>
              <button type="submit" className="login-submit">
                Save application <Icon name="check" size={16} />
              </button>
            </form>
          </section>
        </div>
      )}
    </div>
  )
}
