import React, { useEffect, useMemo, useRef, useState } from 'react'
import { api, downloadWithAuth } from '@/api/client'
import type {
  EnhancedBullet,
  Resume,
  ResumeAnalysis,
  ResumeComparison,
  ResumeEducation,
  ResumeExperience,
  ResumeNlpSummary,
  ResumeTemplate,
  ResumeVersion,
  User,
} from '@/types'
import { Icon, ScoreRing, StatusPill } from './Icon'

interface StudioProps {
  page: string
  user: User
  resumes: Resume[]
  samples: Resume[]
  templates: ResumeTemplate[]
  onResumesChanged: () => Promise<void>
  notify: (msg: string) => void
  navigate: (page: string) => void
}

function ResumePaperPreview({
  draft,
  template,
}: {
  draft: Partial<Resume>
  template?: ResumeTemplate
}) {
  const accent = template?.accent_color || '#27374D'
  const headerStyle = template?.layout_config?.headerStyle || 'split'
  const isCentered = headerStyle === 'centered'
  const isSerif = template?.layout_config?.font === 'Georgia' || template?.layout_config?.font === 'Serif'

  return (
    <div
      className="resume-paper"
      style={{
        fontFamily: isSerif ? 'Georgia, Cambria, serif' : 'Inter, sans-serif',
        borderTop: headerStyle === 'accent-band' ? `6px solid ${accent}` : undefined,
        borderLeft: headerStyle === 'left-bar' ? `5px solid ${accent}` : undefined,
      }}
    >
      <header
        style={{
          borderBottomColor: accent,
          flexDirection: isCentered ? 'column' : 'row',
          textAlign: isCentered ? 'center' : 'left',
          gap: isCentered ? 6 : 12,
        }}
      >
        <div>
          <h2 style={{ color: accent }}>{(draft.full_name || 'Your Name').toUpperCase()}</h2>
          <p style={{ color: accent }}>{draft.target_role || 'Target Role'}</p>
        </div>
        <span style={{ textAlign: isCentered ? 'center' : 'right' }}>
          {draft.email || 'email@example.com'}
          <br />
          {[draft.phone, draft.location].filter(Boolean).join(' · ') || 'Remote'}
        </span>
      </header>

      {draft.summary && (
        <section>
          <h4 style={{ color: accent }}>PROFILE</h4>
          <p>{draft.summary}</p>
        </section>
      )}

      {(draft.experience || []).length > 0 && (
        <section>
          <h4 style={{ color: accent }}>EXPERIENCE</h4>
          {(draft.experience || []).map((exp, idx) => (
            <div className="resume-row" key={idx}>
              <div>
                <b>{exp.role || 'Role'}</b>
                <span>
                  {[exp.company, exp.dates].filter(Boolean).join(' · ')}
                </span>
              </div>
              {(exp.highlights || []).map((hl, hIdx) => (
                <p key={hIdx}>• {hl}</p>
              ))}
            </div>
          ))}
        </section>
      )}

      {(draft.education || []).length > 0 && (
        <section>
          <h4 style={{ color: accent }}>EDUCATION</h4>
          {(draft.education || []).map((edu, idx) => (
            <div key={idx} style={{ marginBottom: 4 }}>
              <b>{edu.degree}</b>
              <p>
                {[edu.school, edu.year].filter(Boolean).join(' · ')}
              </p>
            </div>
          ))}
        </section>
      )}

      {(draft.skills || []).length > 0 && (
        <section>
          <h4 style={{ color: accent }}>SKILLS</h4>
          <p>{(draft.skills || []).join(' · ')}</p>
        </section>
      )}
    </div>
  )
}

function SampleSelectorStrip({
  samples,
  activeId,
  onSelect,
  onDownload,
}: {
  samples: Resume[]
  activeId?: number | null
  onSelect: (sample: Resume) => void
  onDownload?: (sample: Resume, fmt: 'pdf' | 'txt') => void
}) {
  return (
    <div className="sample-strip panel">
      <div className="sample-strip-head">
        <div>
          <strong>Sample Resumes Library</strong>
          <span>Click any sample resume to test instant NLP processing or download it</span>
        </div>
      </div>
      <div className="sample-chips">
        {samples.map((s) => (
          <div className={`sample-chip ${activeId === s.id ? 'active' : ''}`} key={s.id}>
            <button type="button" className="sample-pick" onClick={() => onSelect(s)}>
              <b>{s.sample_category || s.target_role}</b>
              <span>{s.full_name} · ATS {s.ats_score}</span>
            </button>
            {onDownload && (
              <button
                type="button"
                className="sample-dl"
                title={`Download ${s.full_name} sample PDF`}
                onClick={() => onDownload(s, 'pdf')}
              >
                <Icon name="download" size={13} />
              </button>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}

export function ResumeStudio({
  page,
  user,
  resumes,
  samples,
  templates,
  onResumesChanged,
  notify,
  navigate,
}: StudioProps) {
  const primaryResume = useMemo(
    () => resumes.find((r) => r.is_primary) || resumes[0] || null,
    [resumes],
  )

  if (page === 'Resume Templates') {
    return (
      <TemplatesGallery
        templates={templates}
        activeResume={primaryResume}
        onApplied={async () => {
          await onResumesChanged()
          navigate('Create Resume')
        }}
        notify={notify}
      />
    )
  }

  if (page === 'Resume Analyzer') {
    return (
      <ResumeAnalyzerView
        resumes={resumes}
        samples={samples}
        primaryResume={primaryResume}
        onResumesChanged={onResumesChanged}
        notify={notify}
      />
    )
  }

  if (page === 'Resume Summarization') {
    return (
      <ResumeSummarizerView
        resumes={resumes}
        samples={samples}
        primaryResume={primaryResume}
        onResumesChanged={onResumesChanged}
        notify={notify}
      />
    )
  }

  if (page === 'Resume Comparison') {
    return (
      <ResumeComparisonView
        resumes={resumes}
        samples={samples}
        primaryResume={primaryResume}
        notify={notify}
      />
    )
  }

  if (page === 'AI Resume Enhancement') {
    return (
      <ResumeEnhancerView
        resumes={resumes}
        samples={samples}
        primaryResume={primaryResume}
        onResumesChanged={onResumesChanged}
        notify={notify}
      />
    )
  }

  return (
    <CreateResumeBuilder
      user={user}
      resumes={resumes}
      samples={samples}
      templates={templates}
      primaryResume={primaryResume}
      onResumesChanged={onResumesChanged}
      notify={notify}
      navigate={navigate}
    />
  )
}

/* ---------------- 1. CREATE RESUME BUILDER ---------------- */

function CreateResumeBuilder({
  user,
  resumes,
  samples,
  templates,
  primaryResume,
  onResumesChanged,
  notify,
  navigate,
}: {
  user: User
  resumes: Resume[]
  samples: Resume[]
  templates: ResumeTemplate[]
  primaryResume: Resume | null
  onResumesChanged: () => Promise<void>
  notify: (msg: string) => void
  navigate: (page: string) => void
}) {
  const [selectedId, setSelectedId] = useState<number | null>(primaryResume?.id || null)
  const [step, setStep] = useState(0)
  const [saving, setSaving] = useState(false)
  const [newSkill, setNewSkill] = useState('')
  const [versionsOpen, setVersionsOpen] = useState(false)
  const [versions, setVersions] = useState<ResumeVersion[]>([])
  const fileInputRef = useRef<HTMLInputElement>(null)

  const currentResume = useMemo(
    () => resumes.find((r) => r.id === selectedId) || primaryResume,
    [resumes, selectedId, primaryResume],
  )

  const [draft, setDraft] = useState<Partial<Resume>>({
    title: `${user.full_name} Resume`,
    template_id: 'modern-slate',
    full_name: user.full_name,
    email: user.email,
    phone: '',
    location: user.location || 'Remote',
    target_role: user.target_role || 'Senior Product Designer',
    summary: '',
    experience: [{ role: user.current_role || 'Specialist', company: '', dates: '2022 — Present', highlights: [''] }],
    education: [{ degree: '', school: '', year: '' }],
    skills: [],
  })

  useEffect(() => {
    if (currentResume) {
      setSelectedId(currentResume.id)
      setDraft({
        title: currentResume.title,
        template_id: currentResume.template_id,
        full_name: currentResume.full_name,
        email: currentResume.email,
        phone: currentResume.phone,
        location: currentResume.location,
        target_role: currentResume.target_role,
        summary: currentResume.summary,
        experience: currentResume.experience?.length
          ? currentResume.experience
          : [{ role: '', company: '', dates: '', highlights: [''] }],
        education: currentResume.education?.length
          ? currentResume.education
          : [{ degree: '', school: '', year: '' }],
        skills: currentResume.skills || [],
      })
    }
  }, [currentResume?.id, currentResume?.template_id, currentResume?.version])

  const activeTemplate = useMemo(
    () => templates.find((t) => t.id === draft.template_id) || templates[0],
    [templates, draft.template_id],
  )

  const saveResume = async (changeNote = 'Saved edits in AI Resume Studio') => {
    setSaving(true)
    try {
      if (currentResume) {
        const res = await api.resumes.update(currentResume.id, { ...draft, change_note: changeNote })
        setSelectedId(res.resume.id)
        notify(`Resume saved (ATS ${res.resume.ats_score}/100)`)
      } else {
        const res = await api.resumes.create(draft)
        setSelectedId(res.resume.id)
        notify(`Resume created (ATS ${res.resume.ats_score}/100)`)
      }
      await onResumesChanged()
    } catch (err: any) {
      notify(err.message || 'Save failed')
    } finally {
      setSaving(false)
    }
  }

  const handleLoadSample = async (sampleId: number) => {
    if (!sampleId) return
    setSaving(true)
    try {
      const res = await api.samples.clone(sampleId, false)
      await onResumesChanged()
      setSelectedId(res.resume.id)
      notify(`Loaded sample resume: ${res.resume.full_name}`)
    } catch (err: any) {
      notify(err.message || 'Could not load sample')
    } finally {
      setSaving(false)
    }
  }

  const handleUploadFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setSaving(true)
    try {
      const res = await api.resumes.upload(file, draft.target_role || '')
      await onResumesChanged()
      setSelectedId(res.resume.id)
      notify(`Imported '${file.name}' (ATS ${res.analysis.ats_score}/100)`)
    } catch (err: any) {
      notify(err.message || 'Upload failed')
    } finally {
      setSaving(false)
      e.target.value = ''
    }
  }

  const handleRegenerateSummary = async () => {
    try {
      const res = await api.resumes.enhance({
        resume_id: currentResume?.id,
        target_role: draft.target_role,
      })
      if (res.recommended_summary) {
        setDraft((d) => ({ ...d, summary: res.recommended_summary }))
        notify('NLP regenerated tailored professional summary')
      }
    } catch (err: any) {
      notify(err.message || 'Could not regenerate summary')
    }
  }

  const openVersions = async () => {
    if (!currentResume) return
    try {
      const res = await api.resumes.versions(currentResume.id)
      setVersions(res.versions)
      setVersionsOpen(true)
    } catch {
      notify('Unable to load version history')
    }
  }

  const restoreVersion = async (ver: number) => {
    if (!currentResume) return
    try {
      await api.resumes.restoreVersion(currentResume.id, ver)
      await onResumesChanged()
      setVersionsOpen(false)
      notify(`Restored version v${ver}`)
    } catch (err: any) {
      notify(err.message || 'Restore failed')
    }
  }

  const handleExportPdf = async () => {
    if (!currentResume) {
      await saveResume('Exported snapshot')
      return
    }
    try {
      const safeName = (draft.full_name || 'resume').replace(/\s+/g, '_')
      await downloadWithAuth(`/resumes/${currentResume.id}/export?format=pdf`, `${safeName}_Resume.pdf`)
      notify('Downloaded ATS-formatted PDF resume')
    } catch (err: any) {
      notify(err.message || 'PDF export failed')
    }
  }

  const updateExp = (idx: number, patch: Partial<ResumeExperience>) => {
    setDraft((d) => ({
      ...d,
      experience: (d.experience || []).map((item, i) => (i === idx ? { ...item, ...patch } : item)),
    }))
  }

  const updateEdu = (idx: number, patch: Partial<ResumeEducation>) => {
    setDraft((d) => ({
      ...d,
      education: (d.education || []).map((item, i) => (i === idx ? { ...item, ...patch } : item)),
    }))
  }

  const addSkill = () => {
    const sk = newSkill.trim()
    if (!sk) return
    if ((draft.skills || []).includes(sk)) {
      setNewSkill('')
      return
    }
    setDraft((d) => ({ ...d, skills: [...(d.skills || []), sk] }))
    setNewSkill('')
  }

  return (
    <div className="page">
      <div className="page-title">
        <div>
          <StatusPill text="AI Resume Studio" />
          <h1>Create &amp; Edit Resume</h1>
          <p>Build, import, load sample resumes, switch templates, and export ATS PDFs.</p>
        </div>
        <div className="title-actions wrap-actions">
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.docx,.txt,.md"
            style={{ display: 'none' }}
            onChange={handleUploadFile}
          />
          <button className="secondary" onClick={() => fileInputRef.current?.click()} disabled={saving}>
            <Icon name="upload" size={15} /> Upload file
          </button>
          <button className="secondary" onClick={openVersions} disabled={!currentResume}>
            <Icon name="clock" size={15} /> History ({currentResume?.version || 1})
          </button>
          <button className="secondary" onClick={() => saveResume()} disabled={saving}>
            <Icon name="check" size={15} /> {saving ? 'Saving...' : 'Save'}
          </button>
          <button className="primary" onClick={handleExportPdf}>
            <Icon name="download" size={15} /> Export PDF
          </button>
        </div>
      </div>

      <div className="studio-toolbar panel">
        <label>
          Active Resume
          <select
            value={selectedId || ''}
            onChange={(e) => setSelectedId(Number(e.target.value))}
          >
            {resumes.map((r) => (
              <option key={r.id} value={r.id}>
                {r.title} (ATS {r.ats_score}) {r.is_primary ? '★ Primary' : ''}
              </option>
            ))}
          </select>
        </label>
        <label>
          Template Style
          <select
            value={draft.template_id || 'modern-slate'}
            onChange={(e) => setDraft((d) => ({ ...d, template_id: e.target.value }))}
          >
            {templates.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name} ({t.ats_compatibility}% ATS)
              </option>
            ))}
          </select>
        </label>
        <label>
          Load Sample Resume
          <select
            defaultValue=""
            onChange={(e) => {
              const val = Number(e.target.value)
              if (val) handleLoadSample(val)
              e.target.value = ''
            }}
          >
            <option value="">Choose a sample template resume...</option>
            {samples.map((s) => (
              <option key={s.id} value={s.id}>
                {s.sample_category}: {s.full_name} (ATS {s.ats_score})
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="studio-layout">
        <section className="builder panel">
          <div className="steps">
            {['Profile', 'Experience', 'Education', 'Skills', 'Finish'].map((x, i) => (
              <button
                onClick={() => setStep(i)}
                className={i === step ? 'active' : i < step ? 'done' : ''}
                key={x}
              >
                <i>{i < step ? <Icon name="check" size={13} /> : i + 1}</i>
                <span>{x}</span>
              </button>
            ))}
          </div>

          <div className="builder-head">
            <span>STEP {step + 1} OF 5</span>
            <h2>
              {['Personal information', 'Work experience', 'Education', 'Skills & expertise', 'Review & export'][step]}
            </h2>
            <p>
              Target role: <b>{draft.target_role || user.target_role}</b>
            </p>
          </div>

          {step === 0 && (
            <div className="form-section">
              <div className="ai-field">
                <div>
                  <span>
                    <Icon name="sparkles" size={14} /> NLP PROFESSIONAL SUMMARY
                  </span>
                  <button type="button" onClick={handleRegenerateSummary}>
                    <Icon name="wand" size={14} /> Regenerate with NLP
                  </button>
                </div>
                <textarea
                  value={draft.summary || ''}
                  onChange={(e) => setDraft((d) => ({ ...d, summary: e.target.value }))}
                  placeholder="Write a crisp 2-3 sentence summary highlighting years of experience and quantified impact."
                />
              </div>
              <div className="form-grid">
                <label>
                  Resume title
                  <input
                    value={draft.title || ''}
                    onChange={(e) => setDraft((d) => ({ ...d, title: e.target.value }))}
                  />
                </label>
                <label>
                  Target role
                  <input
                    value={draft.target_role || ''}
                    onChange={(e) => setDraft((d) => ({ ...d, target_role: e.target.value }))}
                  />
                </label>
              </div>
              <div className="form-grid">
                <label>
                  Full name
                  <input
                    value={draft.full_name || ''}
                    onChange={(e) => setDraft((d) => ({ ...d, full_name: e.target.value }))}
                  />
                </label>
                <label>
                  Email
                  <input
                    value={draft.email || ''}
                    onChange={(e) => setDraft((d) => ({ ...d, email: e.target.value }))}
                  />
                </label>
              </div>
              <div className="form-grid">
                <label>
                  Phone
                  <input
                    value={draft.phone || ''}
                    onChange={(e) => setDraft((d) => ({ ...d, phone: e.target.value }))}
                    placeholder="+1 (555) 123-4567"
                  />
                </label>
                <label>
                  Location
                  <input
                    value={draft.location || ''}
                    onChange={(e) => setDraft((d) => ({ ...d, location: e.target.value }))}
                  />
                </label>
              </div>
            </div>
          )}

          {step === 1 && (
            <div className="form-section">
              {(draft.experience || []).map((exp, idx) => (
                <div className="subform-card" key={idx}>
                  <div className="subform-head">
                    <strong>Experience #{idx + 1}</strong>
                    {(draft.experience || []).length > 1 && (
                      <button
                        type="button"
                        className="text-link danger"
                        onClick={() =>
                          setDraft((d) => ({
                            ...d,
                            experience: (d.experience || []).filter((_, i) => i !== idx),
                          }))
                        }
                      >
                        Remove
                      </button>
                    )}
                  </div>
                  <div className="form-grid">
                    <label>
                      Role
                      <input
                        value={exp.role}
                        onChange={(e) => updateExp(idx, { role: e.target.value })}
                      />
                    </label>
                    <label>
                      Company
                      <input
                        value={exp.company}
                        onChange={(e) => updateExp(idx, { company: e.target.value })}
                      />
                    </label>
                  </div>
                  <label>
                    Dates
                    <input
                      value={exp.dates}
                      onChange={(e) => updateExp(idx, { dates: e.target.value })}
                      placeholder="2021 — Present"
                    />
                  </label>
                  <label>
                    Impact highlights (one bullet per line)
                    <textarea
                      value={(exp.highlights || []).join('\n')}
                      onChange={(e) =>
                        updateExp(idx, { highlights: e.target.value.split('\n') })
                      }
                    />
                  </label>
                </div>
              ))}
              <button
                type="button"
                className="add-link"
                onClick={() =>
                  setDraft((d) => ({
                    ...d,
                    experience: [
                      ...(d.experience || []),
                      { role: '', company: '', dates: '', highlights: [''] },
                    ],
                  }))
                }
              >
                <Icon name="plus" size={15} /> Add another experience
              </button>
            </div>
          )}

          {step === 2 && (
            <div className="form-section">
              {(draft.education || []).map((edu, idx) => (
                <div className="subform-card" key={idx}>
                  <div className="subform-head">
                    <strong>Education #{idx + 1}</strong>
                    {(draft.education || []).length > 1 && (
                      <button
                        type="button"
                        className="text-link danger"
                        onClick={() =>
                          setDraft((d) => ({
                            ...d,
                            education: (d.education || []).filter((_, i) => i !== idx),
                          }))
                        }
                      >
                        Remove
                      </button>
                    )}
                  </div>
                  <label>
                    School or university
                    <input
                      value={edu.school}
                      onChange={(e) => updateEdu(idx, { school: e.target.value })}
                    />
                  </label>
                  <div className="form-grid">
                    <label>
                      Degree
                      <input
                        value={edu.degree}
                        onChange={(e) => updateEdu(idx, { degree: e.target.value })}
                      />
                    </label>
                    <label>
                      Graduation year
                      <input
                        value={edu.year}
                        onChange={(e) => updateEdu(idx, { year: e.target.value })}
                      />
                    </label>
                  </div>
                </div>
              ))}
              <button
                type="button"
                className="add-link"
                onClick={() =>
                  setDraft((d) => ({
                    ...d,
                    education: [...(d.education || []), { degree: '', school: '', year: '' }],
                  }))
                }
              >
                <Icon name="plus" size={15} /> Add another education
              </button>
            </div>
          )}

          {step === 3 && (
            <div className="form-section">
              <div className="skill-input-row">
                <input
                  value={newSkill}
                  onChange={(e) => setNewSkill(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault()
                      addSkill()
                    }
                  }}
                  placeholder="Add a skill (e.g., Figma, Python, RAG, SQL) and press Enter"
                />
                <button type="button" className="primary" onClick={addSkill}>
                  Add skill
                </button>
              </div>
              <div className="editable-skills">
                {(draft.skills || []).map((sk) => (
                  <span key={sk}>
                    {sk}
                    <button
                      type="button"
                      onClick={() =>
                        setDraft((d) => ({
                          ...d,
                          skills: (d.skills || []).filter((s) => s !== sk),
                        }))
                      }
                      aria-label={`Remove ${sk}`}
                    >
                      ×
                    </button>
                  </span>
                ))}
              </div>
            </div>
          )}

          {step === 4 && (
            <div className="form-section">
              <div className="finish-card">
                <ScoreRing value={currentResume?.ats_score || 82} label="ATS" small />
                <div>
                  <strong>Ready to save &amp; audit</strong>
                  <p>
                    Save your resume to persist in SQLite, run a full NLP audit in
                    Resume Analyzer, or export a clean ATS-formatted PDF.
                  </p>
                </div>
              </div>
              <div className="finish-actions">
                <button className="primary" type="button" onClick={() => saveResume()} disabled={saving}>
                  <Icon name="check" size={15} /> Save &amp; Recalculate ATS Score
                </button>
                <button className="secondary" type="button" onClick={() => navigate('Resume Analyzer')}>
                  Open in Resume Analyzer <Icon name="arrow" size={14} />
                </button>
                <button className="secondary" type="button" onClick={() => navigate('Resume Summarization')}>
                  Summarize with NLP <Icon name="arrow" size={14} />
                </button>
              </div>
            </div>
          )}

          <div className="builder-actions">
            <button
              className="secondary"
              disabled={step === 0}
              onClick={() => setStep(Math.max(0, step - 1))}
            >
              Back
            </button>
            <button
              className="primary"
              onClick={async () => {
                if (step < 4) {
                  setStep(step + 1)
                } else {
                  await saveResume()
                }
              }}
            >
              {step < 4 ? 'Save & continue' : 'Save resume'} <Icon name="arrow" />
            </button>
          </div>
        </section>

        <aside className="preview panel">
          <div className="preview-head">
            <div>
              <h3>Live preview</h3>
              <span>
                {activeTemplate?.name || 'Modern Slate ATS'} · Page 1
              </span>
            </div>
            <button
              type="button"
              className="text-link"
              onClick={() => navigate('Resume Templates')}
            >
              Change template
            </button>
          </div>
          <ResumePaperPreview draft={draft} template={activeTemplate} />
          <div className="ats-banner">
            <ScoreRing value={currentResume?.ats_score || 82} label="ATS" small />
            <div>
              <strong>
                {(currentResume?.ats_score || 82) >= 85
                  ? 'Excellent ATS compatibility'
                  : 'Good ATS structure'}
              </strong>
              <span>Evaluated by NEXORA NLP Audit</span>
            </div>
            <button type="button" onClick={() => navigate('Resume Analyzer')}>
              Full audit
            </button>
          </div>
        </aside>
      </div>

      {versionsOpen && (
        <div className="auth-modal-backdrop" onMouseDown={() => setVersionsOpen(false)}>
          <section className="auth-modal" onMouseDown={(e) => e.stopPropagation()} role="dialog">
            <button className="auth-close" onClick={() => setVersionsOpen(false)}>
              <Icon name="close" />
            </button>
            <span className="login-eyebrow">RESUME VERSION HISTORY</span>
            <h2>Saved snapshots</h2>
            <p>Restore any earlier saved version of {currentResume?.title}.</p>
            <div className="version-list">
              {versions.map((v) => (
                <div className="version-row" key={v.id}>
                  <div>
                    <strong>
                      v{v.version_number} · ATS {v.ats_score}/100
                    </strong>
                    <small>{v.change_note}</small>
                  </div>
                  <button
                    className="secondary small-btn"
                    onClick={() => restoreVersion(v.version_number)}
                  >
                    Restore
                  </button>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}
    </div>
  )
}

/* ---------------- 2. RESUME TEMPLATES (FIXED, NO ACTION PLAN) ---------------- */

function TemplatesGallery({
  templates,
  activeResume,
  onApplied,
  notify,
}: {
  templates: ResumeTemplate[]
  activeResume: Resume | null
  onApplied: () => Promise<void>
  notify: (msg: string) => void
}) {
  const [family, setFamily] = useState('All')
  const [applyingId, setApplyingId] = useState<string | null>(null)

  const filtered = useMemo(
    () =>
      family === 'All'
        ? templates
        : templates.filter((t) => t.family === family),
    [templates, family],
  )

  const applyTemplate = async (tpl: ResumeTemplate) => {
    setApplyingId(tpl.id)
    try {
      await api.templates.apply(tpl.id, activeResume?.id)
      notify(`Applied '${tpl.name}' template to your resume`)
      await onApplied()
    } catch (err: any) {
      notify(err.message || 'Could not apply template')
    } finally {
      setApplyingId(null)
    }
  }

  return (
    <div className="page">
      <div className="page-title">
        <div>
          <StatusPill text="ATS-Friendly Library" />
          <h1>Resume Templates</h1>
          <p>
            Choose a recruiter-tested template engineered for hierarchy, clarity,
            and reliable ATS parsing.
          </p>
        </div>
      </div>

      <div className="filter-row">
        {['All', 'Modern', 'Executive', 'Technical', 'Minimal'].map((f) => (
          <button
            key={f}
            className={family === f ? 'active-chip' : ''}
            onClick={() => setFamily(f)}
          >
            {f}
          </button>
        ))}
        <span>
          {filtered.length} ATS-verified templates · Active:{' '}
          <b>{activeResume?.template_id || 'modern-slate'}</b>
        </span>
      </div>

      <div className="templates-grid">
        {filtered.map((tpl) => {
          const isCurrent = activeResume?.template_id === tpl.id
          return (
            <article className={`template-card panel ${isCurrent ? 'current' : ''}`} key={tpl.id}>
              <div
                className="template-mini-paper"
                style={{ borderTop: `4px solid ${tpl.accent_color}` }}
              >
                <div className="tmp-head">
                  <strong style={{ color: tpl.accent_color }}>
                    {activeResume?.full_name || 'YOUR NAME'}
                  </strong>
                  <span>{activeResume?.target_role || 'Target Role'}</span>
                </div>
                <div className="tmp-line long" />
                <div className="tmp-line" />
                <div className="tmp-section" style={{ color: tpl.accent_color }}>
                  EXPERIENCE
                </div>
                <div className="tmp-line long" />
                <div className="tmp-line short" />
                <div className="tmp-section" style={{ color: tpl.accent_color }}>
                  SKILLS
                </div>
                <div className="tmp-line" />
              </div>

              <div className="template-info">
                <div className="template-head-row">
                  <span className="tpl-family">{tpl.family}</span>
                  <span className="tpl-ats">{tpl.ats_compatibility}% ATS</span>
                </div>
                <h3>{tpl.name}</h3>
                <p>{tpl.description}</p>
                <ul className="tpl-highlights">
                  {tpl.highlights.map((h) => (
                    <li key={h}>
                      <Icon name="check" size={12} /> {h}
                    </li>
                  ))}
                </ul>
                <button
                  className={isCurrent ? 'secondary' : 'primary'}
                  style={{ width: '100%', marginTop: 12 }}
                  disabled={applyingId === tpl.id}
                  onClick={() => applyTemplate(tpl)}
                >
                  {applyingId === tpl.id
                    ? 'Applying...'
                    : isCurrent
                      ? 'Active template · Open in Editor'
                      : 'Use this template'}
                  <Icon name="arrow" size={14} />
                </button>
              </div>
            </article>
          )
        })}
      </div>
    </div>
  )
}

/* ---------------- 3. RESUME ANALYZER (UPLOAD + SAMPLE + NLP) ---------------- */

function ResumeAnalyzerView({
  resumes,
  samples,
  primaryResume,
  onResumesChanged,
  notify,
}: {
  resumes: Resume[]
  samples: Resume[]
  primaryResume: Resume | null
  onResumesChanged: () => Promise<void>
  notify: (msg: string) => void
}) {
  const [selectedResumeId, setSelectedResumeId] = useState<number | null>(primaryResume?.id || null)
  const [customText, setCustomText] = useState('')
  const [targetRole, setTargetRole] = useState(primaryResume?.target_role || '')
  const [jobDesc, setJobDesc] = useState('')
  const [analysis, setAnalysis] = useState<ResumeAnalysis | null>(primaryResume?.analysis || null)
  const [analyzedTitle, setAnalyzedTitle] = useState(primaryResume?.title || '')
  const [loading, setLoading] = useState(false)
  const [uploading, setUploading] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (primaryResume && !analysis) {
      setSelectedResumeId(primaryResume.id)
      setTargetRole(primaryResume.target_role)
      runAnalysis({ resume_id: primaryResume.id })
    }
  }, [primaryResume?.id])

  const runAnalysis = async (opts: { resume_id?: number; text?: string }) => {
    setLoading(true)
    try {
      const res = await api.resumes.analyze({
        ...opts,
        target_role: targetRole,
        job_description: jobDesc,
      })
      setAnalysis(res.analysis)
      setAnalyzedTitle(res.resume_title)
    } catch (err: any) {
      notify(err.message || 'Analysis failed')
    } finally {
      setLoading(false)
    }
  }

  const handleFileUpload = async (file: File) => {
    setUploading(true)
    try {
      const res = await api.resumes.upload(file, targetRole)
      await onResumesChanged()
      setSelectedResumeId(res.resume.id)
      setCustomText(res.extracted_text)
      setAnalysis(res.analysis)
      setAnalyzedTitle(res.resume.title)
      notify(`Uploaded & analyzed '${file.name}' (ATS ${res.analysis.ats_score}/100)`)
    } catch (err: any) {
      notify(err.message || 'File upload failed')
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="page">
      <div className="page-title">
        <div>
          <StatusPill text="NLP Resume Audit" />
          <h1>Resume Analyzer</h1>
          <p>
            Upload PDF/DOCX/TXT files, select a sample resume, or paste text for
            an instant NLP ATS, impact, verb, and keyword audit.
          </p>
        </div>
      </div>

      <SampleSelectorStrip
        samples={samples}
        activeId={selectedResumeId}
        onSelect={(s) => {
          setSelectedResumeId(s.id)
          setTargetRole(s.target_role)
          setCustomText(s.raw_text || '')
          runAnalysis({ resume_id: s.id })
        }}
        onDownload={(s, fmt) =>
          downloadWithAuth(`/samples/${s.id}/download?format=${fmt}`, `${s.sample_slug || 'sample'}.${fmt}`)
        }
      />

      <div className="analyzer-input-grid">
        <section className="panel upload-dropzone">
          <input
            ref={fileRef}
            type="file"
            accept=".pdf,.docx,.txt,.md"
            style={{ display: 'none' }}
            onChange={(e) => {
              const f = e.target.files?.[0]
              if (f) handleFileUpload(f)
              e.target.value = ''
            }}
          />
          <div className="upload-icon">
            <Icon name="upload" size={24} />
          </div>
          <h3>{uploading ? 'Extracting text & running NLP...' : 'Upload your resume'}</h3>
          <p>Supports PDF, DOCX, TXT, and Markdown files (up to 10 MB)</p>
          <button
            type="button"
            className="primary"
            disabled={uploading}
            onClick={() => fileRef.current?.click()}
          >
            <Icon name="upload" size={15} /> Choose resume file
          </button>

          <div className="saved-picker">
            <label>
              Or pick one of your saved resumes
              <select
                value={selectedResumeId || ''}
                onChange={(e) => {
                  const id = Number(e.target.value)
                  if (id) {
                    setSelectedResumeId(id)
                    const found = resumes.find((r) => r.id === id)
                    if (found) setTargetRole(found.target_role)
                    runAnalysis({ resume_id: id })
                  }
                }}
              >
                <option value="">Select saved resume...</option>
                {resumes.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.title} (ATS {r.ats_score})
                  </option>
                ))}
              </select>
            </label>
          </div>
        </section>

        <section className="panel analyzer-paste-box">
          <div className="form-grid">
            <label>
              Target Role Benchmark
              <input
                value={targetRole}
                onChange={(e) => setTargetRole(e.target.value)}
                placeholder="e.g., Senior Product Designer"
              />
            </label>
            <label>
              Optional Job Description Keywords
              <input
                value={jobDesc}
                onChange={(e) => setJobDesc(e.target.value)}
                placeholder="Paste target JD snippet for tailored matching..."
              />
            </label>
          </div>
          <label>
            Resume Text (auto-populated or paste custom text)
            <textarea
              rows={5}
              value={customText}
              onChange={(e) => setCustomText(e.target.value)}
              placeholder="Paste raw resume text here and click Run NLP Audit..."
            />
          </label>
          <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
            <button
              type="button"
              className="primary"
              disabled={loading}
              onClick={() =>
                customText.trim().length > 30
                  ? runAnalysis({ text: customText })
                  : selectedResumeId
                    ? runAnalysis({ resume_id: selectedResumeId })
                    : notify('Upload a file, select a resume, or paste text first')
              }
            >
              <Icon name="sparkles" size={15} /> {loading ? 'Analyzing...' : 'Run NLP Audit'}
            </button>
          </div>
        </section>
      </div>

      {analysis && (
        <div className="audit-results">
          <section className="audit-summary-banner panel">
            <ScoreRing value={analysis.overall_score} label="ATS" />
            <div className="audit-banner-copy">
              <span>AUDITED PROFILE · {analysis.role_family.toUpperCase()}</span>
              <h2>{analyzedTitle || 'Resume Audit Results'}</h2>
              <p>
                {analysis.experience_years}+ years detected · {analysis.readability.word_count} words ·
                Flesch-Kincaid Grade {analysis.readability.flesch_kincaid_grade} (Readability {analysis.readability.readability_grade})
              </p>
            </div>
            <div className="audit-mini-kpis">
              <div>
                <strong>{analysis.impact_score}%</strong>
                <span>Impact &amp; Metrics</span>
              </div>
              <div>
                <strong>{analysis.verb_strength_score}%</strong>
                <span>Verb Strength</span>
              </div>
              <div>
                <strong>{analysis.keyword_score}%</strong>
                <span>Keyword Match</span>
              </div>
              <div>
                <strong>+{analysis.impact_upside_pct}%</strong>
                <span>Potential Lift</span>
              </div>
            </div>
          </section>

          <section className="analysis-grid">
            <article className="panel">
              <div className="panel-head">
                <div>
                  <h3>ATS &amp; Structural Diagnostics</h3>
                  <p>{analysis.quantified_bullets} of {analysis.total_bullets} bullets contain quantified KPIs</p>
                </div>
              </div>
              <div className="check-list">
                {analysis.section_checks.map((chk) => (
                  <div className={`check-row ${chk.passed ? 'pass' : 'fail'}`} key={chk.section}>
                    <i>
                      <Icon name={chk.passed ? 'check' : 'close'} size={13} />
                    </i>
                    <div>
                      <strong>{chk.section}</strong>
                      <span>{chk.detail}</span>
                    </div>
                  </div>
                ))}
              </div>
            </article>

            <article className="panel">
              <div className="panel-head">
                <div>
                  <h3>Keyword &amp; Skill Coverage</h3>
                  <p>{analysis.extracted_skills.length} ontology skills indexed</p>
                </div>
              </div>
              <div className="kw-group">
                <small>VERIFIED TARGET KEYWORDS</small>
                <div className="skill-tags">
                  {analysis.matched_keywords.map((k) => (
                    <span key={k}>
                      <Icon name="check" size={11} /> {k}
                    </span>
                  ))}
                </div>
              </div>
              {analysis.missing_keywords.length > 0 && (
                <div className="kw-group" style={{ marginTop: 14 }}>
                  <small>MISSING BENCHMARK KEYWORDS</small>
                  <div className="skill-tags">
                    {analysis.missing_keywords.map((k) => (
                      <span className="missing" key={k}>
                        Missing: {k}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </article>
          </section>

          <section className="analysis-grid">
            <article className="panel">
              <div className="panel-head">
                <div>
                  <h3>Strengths &amp; Priority Fixes</h3>
                  <p>Explainable NLP feedback</p>
                </div>
              </div>
              <ul className="plain-list">
                {analysis.strengths.map((s) => (
                  <li className="ok" key={s}>
                    <Icon name="check" size={14} /> {s}
                  </li>
                ))}
                {analysis.issues.map((iss, i) => (
                  <li className={`issue ${iss.severity}`} key={i}>
                    <strong>{iss.title}</strong>
                    <span>{iss.detail}</span>
                  </li>
                ))}
              </ul>
            </article>

            <article className="panel">
              <div className="panel-head">
                <div>
                  <h3>Bullet-Level Diagnostics</h3>
                  <p>Passive openers or unquantified lines detected</p>
                </div>
              </div>
              {analysis.weak_bullets.length === 0 ? (
                <p className="muted-note">Every bullet uses strong active phrasing and metrics!</p>
              ) : (
                <div className="bullet-diag-list">
                  {analysis.weak_bullets.map((wb, i) => (
                    <div className="bullet-diag" key={i}>
                      <span className="diag-tag">{wb.issue}</span>
                      <p className="orig">“{wb.original}”</p>
                      <p className="sugg">
                        <strong>Suggested:</strong> {wb.suggestion}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </article>
          </section>
        </div>
      )}
    </div>
  )
}

/* ---------------- 4. RESUME SUMMARIZATION (TEXTRANK + MMR) ---------------- */

function ResumeSummarizerView({
  resumes,
  samples,
  primaryResume,
  onResumesChanged,
  notify,
}: {
  resumes: Resume[]
  samples: Resume[]
  primaryResume: Resume | null
  onResumesChanged: () => Promise<void>
  notify: (msg: string) => void
}) {
  const [selectedId, setSelectedId] = useState<number | null>(primaryResume?.id || null)
  const [customText, setCustomText] = useState('')
  const [summaryData, setSummaryData] = useState<ResumeNlpSummary | null>(primaryResume?.nlp_summary || null)
  const [loading, setLoading] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (primaryResume && !summaryData) {
      runSummarize({ resume_id: primaryResume.id })
    }
  }, [primaryResume?.id])

  const runSummarize = async (opts: { resume_id?: number; text?: string }) => {
    setLoading(true)
    try {
      const res = await api.resumes.summarize(opts)
      setSummaryData(res.nlp_summary)
    } catch (err: any) {
      notify(err.message || 'Summarization failed')
    } finally {
      setLoading(false)
    }
  }

  const handleUpload = async (file: File) => {
    setLoading(true)
    try {
      const res = await api.resumes.upload(file)
      await onResumesChanged()
      setSelectedId(res.resume.id)
      setCustomText(res.extracted_text)
      setSummaryData(res.nlp_summary)
      notify(`Uploaded & summarized '${file.name}'`)
    } catch (err: any) {
      notify(err.message || 'Upload failed')
    } finally {
      setLoading(false)
    }
  }

  const applySummaryToPrimary = async () => {
    if (!primaryResume || !summaryData) return
    try {
      await api.resumes.update(primaryResume.id, {
        summary: summaryData.executive_summary,
        change_note: 'Applied TextRank NLP summary',
      })
      await onResumesChanged()
      notify('Applied generated summary to your primary resume')
    } catch (err: any) {
      notify(err.message || 'Could not update resume')
    }
  }

  return (
    <div className="page">
      <div className="page-title">
        <div>
          <StatusPill text="TextRank + MMR NLP" />
          <h1>Resume Summarization</h1>
          <p>
            Extract executive narratives, seniority level, career themes, and
            quantified outcomes using TextRank sentence centrality.
          </p>
        </div>
        <div className="title-actions">
          <input
            ref={fileRef}
            type="file"
            accept=".pdf,.docx,.txt,.md"
            style={{ display: 'none' }}
            onChange={(e) => {
              const f = e.target.files?.[0]
              if (f) handleUpload(f)
              e.target.value = ''
            }}
          />
          <button className="secondary" onClick={() => fileRef.current?.click()}>
            <Icon name="upload" size={15} /> Upload resume
          </button>
          <select
            className="header-select"
            value={selectedId || ''}
            onChange={(e) => {
              const id = Number(e.target.value)
              if (id) {
                setSelectedId(id)
                setCustomText('')
                runSummarize({ resume_id: id })
              }
            }}
          >
            <option value="">My Saved Resumes...</option>
            {resumes.map((r) => (
              <option key={r.id} value={r.id}>
                {r.title}
              </option>
            ))}
          </select>
        </div>
      </div>

      <SampleSelectorStrip
        samples={samples}
        activeId={selectedId}
        onSelect={(s) => {
          setSelectedId(s.id)
          setCustomText(s.raw_text || '')
          runSummarize({ resume_id: s.id })
        }}
      />

      <section className="panel" style={{ padding: 20, marginBottom: 14 }}>
        <div className="form-section" style={{ marginTop: 0 }}>
          <label style={{ marginTop: 0 }}>
            Or paste resume text to summarize directly
            <textarea
              rows={4}
              value={customText}
              onChange={(e) => setCustomText(e.target.value)}
              placeholder="Paste any resume content here and click Summarize..."
            />
          </label>
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10 }}>
            <button
              className="primary"
              disabled={loading}
              onClick={() =>
                customText.trim().length > 30
                  ? runSummarize({ text: customText })
                  : selectedId
                    ? runSummarize({ resume_id: selectedId })
                    : notify('Select a resume or paste text first')
              }
            >
              <Icon name="sparkles" size={15} /> {loading ? 'Summarizing...' : 'Generate NLP Summary'}
            </button>
          </div>
        </div>
      </section>

      {summaryData && (
        <>
          <section className="intel-metrics">
            <article className="panel">
              <span>Experience &amp; Seniority</span>
              <strong>
                {summaryData.experience_years} yrs · {summaryData.seniority}
              </strong>
              <div>
                <i style={{ width: '88%' }} />
              </div>
            </article>
            <article className="panel">
              <span>Skills Extracted</span>
              <strong>{summaryData.skills_found_count} skills</strong>
              <div>
                <i style={{ width: `${Math.min(100, summaryData.skills_found_count * 5)}%` }} />
              </div>
            </article>
            <article className="panel">
              <span>Quantified Outcomes</span>
              <strong>{summaryData.outcomes_count} metrics</strong>
              <div>
                <i style={{ width: `${Math.min(100, summaryData.outcomes_count * 18)}%` }} />
              </div>
            </article>
          </section>

          <section className="panel summary-narrative-card">
            <div className="panel-head">
              <div>
                <span className="login-eyebrow">{summaryData.algorithm}</span>
                <h3>Executive Narrative — {summaryData.candidate_name}</h3>
              </div>
              <div style={{ display: 'flex', gap: 8 }}>
                <button
                  className="secondary small-btn"
                  onClick={() => {
                    navigator.clipboard?.writeText(summaryData.executive_summary)
                    notify('Summary copied to clipboard')
                  }}
                >
                  <Icon name="copy" size={13} /> Copy
                </button>
                {primaryResume && (
                  <button className="primary small-btn" onClick={applySummaryToPrimary}>
                    Apply to my resume
                  </button>
                )}
              </div>
            </div>
            <p className="exec-summary-text">{summaryData.executive_summary}</p>
            <div className="theme-row">
              {summaryData.career_themes.map((t) => (
                <span className="theme-pill" key={t}>
                  {t}
                </span>
              ))}
            </div>
          </section>

          <section className="analysis-grid">
            <article className="panel">
              <div className="panel-head">
                <div>
                  <h3>Top TextRank Career Highlights</h3>
                  <p>Ranked by TF-IDF sentence graph centrality &amp; MMR diversity</p>
                </div>
              </div>
              <div className="highlights-list">
                {summaryData.key_highlights.map((h, i) => (
                  <div className="highlight-item" key={i}>
                    <b>Rank {(h.importance_score * 100).toFixed(1)}</b>
                    <p>{h.sentence}</p>
                  </div>
                ))}
              </div>
            </article>

            <article className="panel">
              <div className="panel-head">
                <div>
                  <h3>Categorized Competency Map</h3>
                  <p>Domain: {summaryData.role_family}</p>
                </div>
              </div>
              {Object.entries(summaryData.grouped_skills).map(([cat, list]) => (
                <div key={cat} style={{ marginTop: 12 }}>
                  <small className="cat-label">{cat}</small>
                  <div className="skill-tags" style={{ marginTop: 5 }}>
                    {list.map((s) => (
                      <span key={s}>
                        <Icon name="check" size={11} /> {s}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </article>
          </section>
        </>
      )}
    </div>
  )
}

/* ---------------- 5. RESUME COMPARISON (SIDE BY SIDE NLP) ---------------- */

function ResumeComparisonView({
  resumes,
  samples,
  primaryResume,
  notify,
}: {
  resumes: Resume[]
  samples: Resume[]
  primaryResume: Resume | null
  notify: (msg: string) => void
}) {
  const allOptions = useMemo(() => [...resumes, ...samples], [resumes, samples])
  const [idA, setIdA] = useState<number>(primaryResume?.id || allOptions[0]?.id || 0)
  const [idB, setIdB] = useState<number>(samples[0]?.id || allOptions[1]?.id || 0)
  const [result, setResult] = useState<ResumeComparison | null>(null)
  const [loading, setLoading] = useState(false)

  const runCompare = async () => {
    if (!idA || !idB) return
    setLoading(true)
    try {
      const res = await api.resumes.compare({ resume_a_id: idA, resume_b_id: idB })
      setResult(res.comparison)
    } catch (err: any) {
      notify(err.message || 'Comparison failed')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (idA && idB) runCompare()
  }, [idA, idB])

  return (
    <div className="page">
      <div className="page-title">
        <div>
          <StatusPill text="Version & Benchmark Diff" />
          <h1>Resume Comparison</h1>
          <p>
            Compare your resume versions or benchmark against sample resumes using
            TF-IDF cosine similarity and keyword coverage.
          </p>
        </div>
      </div>

      <div className="studio-toolbar panel">
        <label>
          Resume A (Baseline)
          <select value={idA} onChange={(e) => setIdA(Number(e.target.value))}>
            {allOptions.map((r) => (
              <option key={r.id} value={r.id}>
                {r.is_sample ? '[Sample] ' : ''}
                {r.title} (ATS {r.ats_score})
              </option>
            ))}
          </select>
        </label>
        <label>
          Resume B (Comparison)
          <select value={idB} onChange={(e) => setIdB(Number(e.target.value))}>
            {allOptions.map((r) => (
              <option key={r.id} value={r.id}>
                {r.is_sample ? '[Sample] ' : ''}
                {r.title} (ATS {r.ats_score})
              </option>
            ))}
          </select>
        </label>
        <button className="primary" onClick={runCompare} disabled={loading} style={{ alignSelf: 'end' }}>
          {loading ? 'Comparing...' : 'Compare'} <Icon name="arrow" size={14} />
        </button>
      </div>

      {result && (
        <>
          <section className="intel-metrics">
            <article className="panel">
              <span>ATS Score Delta (B vs A)</span>
              <strong>
                {result.deltas.ats_delta >= 0 ? `+${result.deltas.ats_delta}` : result.deltas.ats_delta} pts
              </strong>
              <div>
                <i style={{ width: `${Math.min(100, Math.abs(result.deltas.ats_delta) * 5 + 30)}%` }} />
              </div>
            </article>
            <article className="panel">
              <span>Semantic TF-IDF Similarity</span>
              <strong>{result.deltas.cosine_similarity_pct}%</strong>
              <div>
                <i style={{ width: `${result.deltas.cosine_similarity_pct}%` }} />
              </div>
            </article>
            <article className="panel">
              <span>Stronger Version</span>
              <strong>
                {result.winner === 'Tie' ? 'Tie' : `Resume ${result.winner}`}
              </strong>
              <div>
                <i style={{ width: '90%' }} />
              </div>
            </article>
          </section>

          <section className="analysis-grid">
            <article className="panel">
              <div className="panel-head">
                <div>
                  <h3>Metrics Side-by-Side</h3>
                  <p>NLP scorecard comparison</p>
                </div>
              </div>
              <table className="compare-table">
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th>Resume A</th>
                    <th>Resume B</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>ATS Score</td>
                    <td><strong>{result.resume_a.ats_score}/100</strong></td>
                    <td><strong>{result.resume_b.ats_score}/100</strong></td>
                  </tr>
                  <tr>
                    <td>Impact &amp; Metrics</td>
                    <td>{result.resume_a.impact_score}%</td>
                    <td>{result.resume_b.impact_score}%</td>
                  </tr>
                  <tr>
                    <td>Keyword Match</td>
                    <td>{result.resume_a.keyword_score}%</td>
                    <td>{result.resume_b.keyword_score}%</td>
                  </tr>
                  <tr>
                    <td>Readability</td>
                    <td>{result.resume_a.readability_grade}</td>
                    <td>{result.resume_b.readability_grade}</td>
                  </tr>
                  <tr>
                    <td>Quantified Bullets</td>
                    <td>{result.resume_a.quantified_bullets}</td>
                    <td>{result.resume_b.quantified_bullets}</td>
                  </tr>
                  <tr>
                    <td>Word Count</td>
                    <td>{result.resume_a.word_count}</td>
                    <td>{result.resume_b.word_count}</td>
                  </tr>
                </tbody>
              </table>
            </article>

            <article className="panel">
              <div className="panel-head">
                <div>
                  <h3>Keyword &amp; Skill Overlap</h3>
                  <p>{result.shared_skills.length} shared skills</p>
                </div>
              </div>
              <div className="kw-group">
                <small>SHARED SKILLS</small>
                <div className="skill-tags">
                  {result.shared_skills.map((s) => (
                    <span key={s}>{s}</span>
                  ))}
                </div>
              </div>
              <div className="kw-group" style={{ marginTop: 12 }}>
                <small>UNIQUE TO RESUME A</small>
                <div className="skill-tags">
                  {result.unique_to_a.map((s) => (
                    <span className="missing" key={s}>{s}</span>
                  ))}
                </div>
              </div>
              <div className="kw-group" style={{ marginTop: 12 }}>
                <small>UNIQUE TO RESUME B</small>
                <div className="skill-tags">
                  {result.unique_to_b.map((s) => (
                    <span key={s}>+ {s}</span>
                  ))}
                </div>
              </div>
            </article>
          </section>
        </>
      )}
    </div>
  )
}

/* ---------------- 6. AI RESUME ENHANCEMENT ---------------- */

function ResumeEnhancerView({
  resumes,
  samples,
  primaryResume,
  onResumesChanged,
  notify,
}: {
  resumes: Resume[]
  samples: Resume[]
  primaryResume: Resume | null
  onResumesChanged: () => Promise<void>
  notify: (msg: string) => void
}) {
  const [selectedId, setSelectedId] = useState<number | null>(primaryResume?.id || null)
  const [bulletsText, setBulletsText] = useState(
    'Responsible for designing user onboarding screens.\nWorked on design system components with engineers.\nHelped with user interviews and feedback.',
  )
  const [targetRole, setTargetRole] = useState(primaryResume?.target_role || 'Senior Product Designer')
  const [enhanced, setEnhanced] = useState<EnhancedBullet[]>([])
  const [loading, setLoading] = useState(false)

  const runEnhance = async (fromResumeId?: number) => {
    setLoading(true)
    try {
      const res = await api.resumes.enhance({
        resume_id: fromResumeId,
        bullets: fromResumeId ? undefined : bulletsText.split('\n').filter((x) => x.trim()),
        target_role: targetRole,
      })
      setEnhanced(res.enhanced_bullets)
      notify('NLP generated quantified STAR bullet enhancements')
    } catch (err: any) {
      notify(err.message || 'Enhancement failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="page">
      <div className="page-title">
        <div>
          <StatusPill text="Generative & Rule NLP" />
          <h1>AI Resume Enhancement</h1>
          <p>
            Transform passive descriptions into active, quantified STAR
            accomplishments tailored to your target role.
          </p>
        </div>
      </div>

      <SampleSelectorStrip
        samples={samples}
        activeId={selectedId}
        onSelect={(s) => {
          setSelectedId(s.id)
          setTargetRole(s.target_role)
          const hl = (s.experience || []).flatMap((e) => e.highlights || [])
          setBulletsText(hl.join('\n'))
          runEnhance(s.id)
        }}
      />

      <section className="panel" style={{ padding: 22 }}>
        <div className="form-grid">
          <label>
            Load bullets from my saved resume
            <select
              value={selectedId || ''}
              onChange={(e) => {
                const id = Number(e.target.value)
                if (id) {
                  setSelectedId(id)
                  const found = resumes.find((r) => r.id === id)
                  if (found) {
                    setTargetRole(found.target_role)
                    setBulletsText(
                      (found.experience || []).flatMap((ex) => ex.highlights || []).join('\n'),
                    )
                  }
                }
              }}
            >
              <option value="">Choose saved resume...</option>
              {resumes.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.title}
                </option>
              ))}
            </select>
          </label>
          <label>
            Target Role Context
            <input
              value={targetRole}
              onChange={(e) => setTargetRole(e.target.value)}
            />
          </label>
        </div>
        <div className="form-section">
          <label>
            Bullet points to enhance (one per line)
            <textarea
              rows={5}
              value={bulletsText}
              onChange={(e) => setBulletsText(e.target.value)}
            />
          </label>
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10 }}>
            <button className="primary" onClick={() => runEnhance()} disabled={loading}>
              <Icon name="wand" size={15} /> {loading ? 'Enhancing...' : 'Enhance bullets with NLP'}
            </button>
          </div>
        </div>
      </section>

      {enhanced.length > 0 && (
        <section className="enhanced-list">
          {enhanced.map((item, idx) => (
            <article className="panel enhanced-card" key={idx}>
              <div className="enhanced-tags">
                {item.changes.map((c) => (
                  <span key={c}>{c}</span>
                ))}
              </div>
              <div className="enhanced-compare">
                <div>
                  <small>ORIGINAL</small>
                  <p>{item.original}</p>
                </div>
                <div>
                  <small>ENHANCED</small>
                  <p className="improved">{item.enhanced}</p>
                </div>
              </div>
              <div className="enhanced-actions">
                <button
                  className="secondary small-btn"
                  onClick={() => {
                    navigator.clipboard?.writeText(item.enhanced)
                    notify('Enhanced bullet copied to clipboard')
                  }}
                >
                  <Icon name="copy" size={13} /> Copy enhanced bullet
                </button>
                {primaryResume && (
                  <button
                    className="primary small-btn"
                    onClick={async () => {
                      const exps = [...(primaryResume.experience || [])]
                      if (!exps.length) {
                        exps.push({ role: targetRole, company: 'Current Organization', dates: 'Present', highlights: [item.enhanced] })
                      } else {
                        exps[0] = {
                          ...exps[0],
                          highlights: [...(exps[0].highlights || []), item.enhanced],
                        }
                      }
                      await api.resumes.update(primaryResume.id, {
                        experience: exps,
                        change_note: 'Added NLP enhanced bullet',
                      })
                      await onResumesChanged()
                      notify('Added enhanced bullet to your primary resume')
                    }}
                  >
                    <Icon name="plus" size={13} /> Add to primary resume
                  </button>
                )}
              </div>
            </article>
          ))}
        </section>
      )}
    </div>
  )
}
