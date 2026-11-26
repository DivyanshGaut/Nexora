import React, { useEffect, useState } from 'react'
import { api } from '@/api/client'
import type {
  ActionPlanItem,
  CareerPathPrediction,
  Course,
  InterviewPack,
  Resume,
  SkillGapResult,
  TrendingSkill,
  User,
} from '@/types'
import { Icon, StatusPill } from './Icon'

export function CareerIntelligence({
  page,
  user,
  resumes,
  samples,
  notify,
}: {
  page: string
  user: User
  resumes: Resume[]
  samples: Resume[]
  notify: (msg: string) => void
}) {
  if (page === 'Skill Gap Analysis') {
    return <SkillGapAndActionPlanView user={user} resumes={resumes} notify={notify} />
  }
  if (page === 'Trending Skills') {
    return <TrendingSkillsView notify={notify} />
  }
  if (page === 'Career Path Prediction') {
    return <CareerPathView user={user} notify={notify} />
  }
  if (page === 'Interview Question Generator') {
    return <InterviewGeneratorView user={user} notify={notify} />
  }
  return <ResumeSimilarityView resumes={resumes} samples={samples} notify={notify} />
}

/* ---------------- SKILL GAP ANALYSIS + ACTION PLAN ---------------- */

function SkillGapAndActionPlanView({
  user,
  resumes,
  notify,
}: {
  user: User
  resumes: Resume[]
  notify: (msg: string) => void
}) {
  const [targetRole, setTargetRole] = useState(user.target_role || 'Senior Product Designer')
  const [selectedResumeId, setSelectedResumeId] = useState<number | undefined>(
    resumes.find((r) => r.is_primary)?.id || resumes[0]?.id,
  )
  const [gaps, setGaps] = useState<SkillGapResult | null>(null)
  const [actionItems, setActionItems] = useState<ActionPlanItem[]>([])
  const [filter, setFilter] = useState<'all' | 'active' | 'completed'>('all')
  const [loading, setLoading] = useState(true)

  // Custom Action Item form
  const [newTitle, setNewTitle] = useState('')
  const [newSkill, setNewSkill] = useState('')
  const [newPriority, setNewPriority] = useState<'High' | 'Medium' | 'Low'>('High')

  const loadAll = async () => {
    setLoading(true)
    try {
      const [gapRes, apRes] = await Promise.all([
        api.career.skillGaps(targetRole, selectedResumeId),
        api.actionPlan.list(),
      ])
      setGaps(gapRes.skill_gaps)
      setActionItems(apRes.items)
    } catch (err: any) {
      notify(err.message || 'Could not compute skill gaps')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadAll()
  }, [selectedResumeId])

  const addGapToActionPlan = async (gap: SkillGapResult['missing_gaps'][number]) => {
    try {
      const res = await api.actionPlan.create({
        title: gap.recommended_course
          ? `Learn ${gap.skill}: ${gap.recommended_course.title}`
          : `Master ${gap.skill} for ${gaps?.target_role || targetRole}`,
        description: gap.impact_note,
        skill_tag: gap.skill,
        priority: gap.priority,
        estimated_time: gap.estimated_time,
        course_id: gap.recommended_course?.id || null,
      })
      setActionItems((prev) => [res.item, ...prev])
      notify(`Added '${gap.skill}' to your Action Plan`)
    } catch (err: any) {
      notify(err.message || 'Already in your Action Plan')
    }
  }

  const addCustomGoal = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!newTitle.trim()) return
    try {
      const res = await api.actionPlan.create({
        title: newTitle.trim(),
        skill_tag: newSkill.trim() || 'Career Growth',
        priority: newPriority,
        estimated_time: '2 weeks',
      })
      setActionItems((prev) => [res.item, ...prev])
      setNewTitle('')
      setNewSkill('')
      notify('Custom milestone added to Action Plan')
    } catch (err: any) {
      notify(err.message || 'Could not add item')
    }
  }

  const updateItemStatus = async (id: number, status: ActionPlanItem['status']) => {
    try {
      const res = await api.actionPlan.update(id, { status })
      setActionItems((prev) => prev.map((it) => (it.id === id ? res.item : it)))
      notify(status === 'completed' ? 'Milestone completed!' : 'Status updated')
    } catch (err: any) {
      notify(err.message || 'Update failed')
    }
  }

  const deleteItem = async (id: number) => {
    try {
      await api.actionPlan.delete(id)
      setActionItems((prev) => prev.filter((it) => it.id !== id))
      notify('Removed from Action Plan')
    } catch (err: any) {
      notify(err.message || 'Delete failed')
    }
  }

  const completedCount = actionItems.filter((a) => a.status === 'completed').length
  const completionPct = actionItems.length
    ? Math.round((completedCount / actionItems.length) * 100)
    : 0

  const filteredPlan = actionItems.filter((it) => {
    if (filter === 'active') return it.status !== 'completed'
    if (filter === 'completed') return it.status === 'completed'
    return true
  })

  return (
    <div className="page">
      <div className="page-title">
        <div>
          <StatusPill text="Market Readiness & Action Plan" />
          <h1>Skill Gap Analysis</h1>
          <p>
            NLP benchmarks your resume against live role demand—add gaps and
            recommended courses straight into your Career Action Plan below.
          </p>
        </div>
      </div>

      <div className="studio-toolbar panel">
        <label>
          Target Role Benchmark
          <input
            value={targetRole}
            onChange={(e) => setTargetRole(e.target.value)}
            placeholder="Senior Product Designer, ML Engineer..."
          />
        </label>
        <label>
          Resume Analyzed
          <select
            value={selectedResumeId || ''}
            onChange={(e) => setSelectedResumeId(Number(e.target.value))}
          >
            {resumes.map((r) => (
              <option key={r.id} value={r.id}>
                {r.title}
              </option>
            ))}
          </select>
        </label>
        <button className="primary" onClick={loadAll} disabled={loading} style={{ alignSelf: 'end' }}>
          <Icon name="refresh" size={14} /> {loading ? 'Analyzing...' : 'Refresh analysis'}
        </button>
      </div>

      {gaps && (
        <>
          <section className="intel-metrics">
            <article className="panel">
              <span>Role Readiness ({gaps.role_family})</span>
              <strong>{gaps.readiness_pct}%</strong>
              <div>
                <i style={{ width: `${gaps.readiness_pct}%` }} />
              </div>
            </article>
            <article className="panel">
              <span>Priority Skill Gaps</span>
              <strong>
                {gaps.priority_gaps_count} high ({gaps.total_gaps_count} total)
              </strong>
              <div>
                <i style={{ width: `${Math.min(100, gaps.total_gaps_count * 16)}%` }} />
              </div>
            </article>
            <article className="panel">
              <span>Action Plan Progress</span>
              <strong>
                {completedCount}/{actionItems.length} ({completionPct}%)
              </strong>
              <div>
                <i style={{ width: `${completionPct}%` }} />
              </div>
            </article>
          </section>

          <section className="analysis-grid">
            <article className="panel">
              <div className="panel-head">
                <div>
                  <h3>Skill Proficiency vs. Market Demand</h3>
                  <p>Verified skills vs. gaps for {gaps.target_role}</p>
                </div>
              </div>
              {gaps.skill_breakdown.map((row) => (
                <div className="analysis-row" key={row.skill}>
                  <div>
                    <span>
                      {row.skill}{' '}
                      <small style={{ color: row.present ? '#25826a' : '#c0666b', marginLeft: 6 }}>
                        {row.present ? '✓ Verified' : 'Gap'}
                      </small>
                    </span>
                    <strong>{row.proficiency}%</strong>
                  </div>
                  <div>
                    <i
                      style={{
                        width: `${row.proficiency}%`,
                        opacity: row.present ? 1 : 0.45,
                      }}
                    />
                  </div>
                </div>
              ))}
            </article>

            <article className="panel recommendation">
              <div className="recommend-icon">
                <Icon name="sparkles" />
              </div>
              <span>PRIORITY RECOMMENDATIONS</span>
              <h3>Close your top gaps</h3>
              <p>
                {gaps.missing_gaps.length === 0
                  ? 'Your profile matches all core benchmark skills! Keep adding quantified achievements.'
                  : `Adding ${gaps.missing_gaps
                      .slice(0, 3)
                      .map((g) => g.skill)
                      .join(', ')} will raise your readiness for ${gaps.target_role}.`}
              </p>
              <div className="gap-quick-cards">
                {gaps.missing_gaps.slice(0, 3).map((g) => (
                  <div className="gap-quick-item" key={g.skill}>
                    <div>
                      <strong>
                        {g.skill} · {g.priority} Priority
                      </strong>
                      <span>{g.impact_note}</span>
                      {g.recommended_course && (
                        <small>
                          Course: {g.recommended_course.title} (${g.recommended_course.sale_price_usd.toFixed(0)})
                        </small>
                      )}
                    </div>
                    <button type="button" onClick={() => addGapToActionPlan(g)}>
                      Add to action plan <Icon name="plus" size={14} />
                    </button>
                  </div>
                ))}
              </div>
            </article>
          </section>

          {gaps.missing_gaps.length > 0 && (
            <section className="panel" style={{ padding: 22, marginTop: 14 }}>
              <div className="panel-head">
                <div>
                  <h3>Detailed Skill Gaps &amp; Recommended Courses</h3>
                  <p>Click “Add to action plan” on any gap to schedule it below</p>
                </div>
              </div>
              <div className="gaps-card-grid">
                {gaps.missing_gaps.map((g) => (
                  <div className="gap-detail-card" key={g.skill}>
                    <div className="gap-card-top">
                      <span className={`prio-badge ${g.priority.toLowerCase()}`}>{g.priority}</span>
                      <strong>{g.skill}</strong>
                      <small>{g.market_demand_pct}% demand</small>
                    </div>
                    <p>{g.impact_note}</p>
                    {g.recommended_course && (
                      <div className="gap-course-mini">
                        <strong>{g.recommended_course.title}</strong>
                        <span>
                          {g.recommended_course.provider} · ${g.recommended_course.sale_price_usd.toFixed(0)}{' '}
                          <s>${g.recommended_course.price_usd.toFixed(0)}</s>
                        </span>
                      </div>
                    )}
                    <button
                      type="button"
                      className="primary small-btn"
                      onClick={() => addGapToActionPlan(g)}
                    >
                      <Icon name="plus" size={13} /> Add to action plan
                    </button>
                  </div>
                ))}
              </div>
            </section>
          )}
        </>
      )}

      {/* FUNCTIONAL ACTION PLAN UNDER SKILL GAP ANALYSIS */}
      <section className="panel action-plan-board" style={{ marginTop: 16 }}>
        <div className="ap-header">
          <div>
            <span className="login-eyebrow">CAREER INTELLIGENCE · ACTION PLAN</span>
            <h2>Your Skill Gap Action Plan</h2>
            <p>
              Track skill milestones, courses, and career upgrades persisted in
              your NEXORA database.
            </p>
          </div>
          <div className="segmented">
            {(
              [
                ['all', `All (${actionItems.length})`],
                ['active', `Active (${actionItems.length - completedCount})`],
                ['completed', `Completed (${completedCount})`],
              ] as const
            ).map(([k, lbl]) => (
              <button
                key={k}
                className={filter === k ? 'active' : ''}
                onClick={() => setFilter(k)}
              >
                {lbl}
              </button>
            ))}
          </div>
        </div>

        <form className="ap-add-form" onSubmit={addCustomGoal}>
          <input
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            placeholder="Add custom action plan milestone (e.g., Build portfolio case study with SQL metrics)"
            required
          />
          <input
            value={newSkill}
            onChange={(e) => setNewSkill(e.target.value)}
            placeholder="Skill tag (e.g., SQL)"
            style={{ maxWidth: 160 }}
          />
          <select
            value={newPriority}
            onChange={(e) => setNewPriority(e.target.value as 'High' | 'Medium' | 'Low')}
          >
            <option value="High">High Priority</option>
            <option value="Medium">Medium Priority</option>
            <option value="Low">Low Priority</option>
          </select>
          <button type="submit" className="primary">
            <Icon name="plus" size={15} /> Add milestone
          </button>
        </form>

        <div className="ap-list">
          {filteredPlan.length === 0 ? (
            <div className="ap-empty">
              <Icon name="target" size={24} />
              <strong>No action plan items in this view</strong>
              <p>Click “Add to action plan” on any skill gap above or create a custom goal.</p>
            </div>
          ) : (
            filteredPlan.map((item) => (
              <article
                className={`ap-item ${item.status === 'completed' ? 'done' : ''}`}
                key={item.id}
              >
                <button
                  type="button"
                  className={`ap-check ${item.status === 'completed' ? 'checked' : ''}`}
                  aria-label="Toggle completed"
                  onClick={() =>
                    updateItemStatus(
                      item.id,
                      item.status === 'completed' ? 'pending' : 'completed',
                    )
                  }
                >
                  {item.status === 'completed' && <Icon name="check" size={13} />}
                </button>
                <div className="ap-item-body">
                  <div className="ap-item-meta">
                    <span className={`prio-badge ${item.priority.toLowerCase()}`}>
                      {item.priority}
                    </span>
                    {item.skill_tag && <span className="ap-skill">{item.skill_tag}</span>}
                    <span className="ap-time">
                      <Icon name="clock" size={11} /> {item.estimated_time}
                    </span>
                  </div>
                  <h4>{item.title}</h4>
                  {item.description && <p>{item.description}</p>}
                  {item.course && (
                    <a
                      href={item.course.url}
                      target="_blank"
                      rel="noreferrer"
                      className="ap-course-link"
                    >
                      <Icon name="book" size={12} /> {item.course.title} ({item.course.provider} · ${item.course.sale_price_usd.toFixed(0)})
                      <Icon name="external" size={11} />
                    </a>
                  )}
                </div>
                <div className="ap-item-controls">
                  <select
                    value={item.status}
                    onChange={(e) =>
                      updateItemStatus(item.id, e.target.value as ActionPlanItem['status'])
                    }
                  >
                    <option value="pending">Pending</option>
                    <option value="in_progress">In Progress</option>
                    <option value="completed">Completed</option>
                  </select>
                  <button
                    type="button"
                    className="icon-plain"
                    title="Delete item"
                    onClick={() => deleteItem(item.id)}
                  >
                    <Icon name="trash" size={15} />
                  </button>
                </div>
              </article>
            ))
          )}
        </div>
      </section>
    </div>
  )
}

/* ---------------- TRENDING SKILLS ---------------- */

function TrendingSkillsView({ notify }: { notify: (msg: string) => void }) {
  const [family, setFamily] = useState('All')
  const [trends, setTrends] = useState<TrendingSkill[]>([])
  const [courses, setCourses] = useState<Course[]>([])

  useEffect(() => {
    api.career
      .trends(family)
      .then((res) => {
        setTrends(res.trends)
        setCourses(res.courses)
      })
      .catch((err) => notify(err.message))
  }, [family])

  return (
    <div className="page">
      <div className="page-title">
        <div>
          <StatusPill text="Market Topic Modeling" />
          <h1>Trending Skills</h1>
          <p>Emerging high-growth competencies and salary impact across tech roles.</p>
        </div>
      </div>

      <div className="filter-row">
        {['All', 'Product Design', 'AI / ML & NLP', 'Software Engineering', 'Data & Analytics', 'Product Management'].map((f) => (
          <button key={f} className={family === f ? 'active-chip' : ''} onClick={() => setFamily(f)}>
            {f}
          </button>
        ))}
      </div>

      <div className="trends-grid">
        {trends.map((t) => (
          <article className="panel trend-card" key={t.id}>
            <div className="trend-top">
              <span className="tpl-family">{t.role_family}</span>
              <span className="growth-pill">+{t.growth_pct}% YoY</span>
            </div>
            <h3>{t.skill_name}</h3>
            <p>{t.summary}</p>
            <div className="trend-stats">
              <span>Demand score: <strong>{t.demand_score}/100</strong></span>
              <span>Avg salary lift: <strong>{t.avg_salary_lift}</strong></span>
            </div>
          </article>
        ))}
      </div>

      <section className="panel" style={{ padding: 22, marginTop: 16 }}>
        <div className="panel-head">
          <div>
            <h3>Top Upskilling Courses</h3>
            <p>Curated paid courses matching fast-growing industry skills</p>
          </div>
        </div>
        <div className="gaps-card-grid" style={{ marginTop: 14 }}>
          {courses.slice(0, 6).map((c) => (
            <div className="gap-detail-card" key={c.id}>
              <div className="gap-card-top">
                <span className="tpl-family">{c.category}</span>
                <small>{c.rating} ★</small>
              </div>
              <strong>{c.title}</strong>
              <p>{c.provider} · {c.duration} · {c.level}</p>
              <div className="notif-course-price" style={{ justifyContent: 'space-between', display: 'flex', alignItems: 'center' }}>
                <span>
                  <b>${c.sale_price_usd.toFixed(0)}</b> <s>${c.price_usd.toFixed(0)}</s>
                </span>
                <a href={c.url} target="_blank" rel="noreferrer" className="secondary small-btn" style={{ textDecoration: 'none' }}>
                  View course <Icon name="external" size={12} />
                </a>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}

/* ---------------- CAREER PATH PREDICTION ---------------- */

function CareerPathView({ user, notify }: { user: User; notify: (msg: string) => void }) {
  const [targetRole, setTargetRole] = useState(user.target_role || 'Senior Product Designer')
  const [path, setPath] = useState<CareerPathPrediction | null>(null)

  const loadPath = () => {
    api.career
      .path(targetRole)
      .then((res) => setPath(res.career_path))
      .catch((err) => notify(err.message))
  }

  useEffect(() => {
    loadPath()
  }, [])

  return (
    <div className="page">
      <div className="page-title">
        <div>
          <StatusPill text="Trajectory Forecast" />
          <h1>Career Path Prediction</h1>
          <p>Realistic progression tiers, timeline estimation, and promotion milestones.</p>
        </div>
      </div>

      <div className="studio-toolbar panel">
        <label>
          Explore Target Role Ladder
          <input value={targetRole} onChange={(e) => setTargetRole(e.target.value)} />
        </label>
        <button className="primary" onClick={loadPath} style={{ alignSelf: 'end' }}>
          Forecast Career Path <Icon name="arrow" size={14} />
        </button>
      </div>

      {path && (
        <>
          <section className="intel-metrics">
            <article className="panel">
              <span>Current Estimated Tier</span>
              <strong>{path.current_tier}</strong>
              <div><i style={{ width: '75%' }} /></div>
            </article>
            <article className="panel">
              <span>Next Role Readiness</span>
              <strong>{path.readiness_pct}% ({path.next_tier})</strong>
              <div><i style={{ width: `${path.readiness_pct}%` }} /></div>
            </article>
            <article className="panel">
              <span>Estimated Transition Timeline</span>
              <strong>~{path.estimated_months} months</strong>
              <div><i style={{ width: '70%' }} /></div>
            </article>
          </section>

          <section className="panel" style={{ padding: 24, marginTop: 14 }}>
            <div className="panel-head">
              <div>
                <h3>{path.role_family} Progression Ladder</h3>
                <p>Mapped from your experience and verified skills</p>
              </div>
            </div>
            <div className="ladder-row">
              {path.ladder.map((tier, idx) => (
                <div
                  key={tier}
                  className={`ladder-step ${idx <= (path.current_index || 0) ? 'reached' : idx === (path.current_index || 0) + 1 ? 'next' : ''}`}
                >
                  <span>0{idx + 1}</span>
                  <strong>{tier}</strong>
                </div>
              ))}
            </div>
            <div className="milestones-list">
              {(path.milestones || []).map((m) => (
                <div className="milestone-card" key={m.step}>
                  <b>{m.step}</b>
                  <div>
                    <strong>{m.title}</strong>
                    <p>{m.detail}</p>
                  </div>
                  <span className={`status-tag ${m.status}`}>{m.status.replace('_', ' ')}</span>
                </div>
              ))}
            </div>
          </section>
        </>
      )}
    </div>
  )
}

/* ---------------- INTERVIEW QUESTION GENERATOR ---------------- */

function InterviewGeneratorView({ user, notify }: { user: User; notify: (msg: string) => void }) {
  const [targetRole, setTargetRole] = useState(user.target_role || 'Senior Product Designer')
  const [company, setCompany] = useState('Linear')
  const [pack, setPack] = useState<InterviewPack | null>(null)
  const [loading, setLoading] = useState(false)
  const [notes, setNotes] = useState<Record<string, string>>({})

  const generate = async () => {
    setLoading(true)
    try {
      const res = await api.career.interviewQuestions(targetRole, company)
      setPack(res.interview_pack)
    } catch (err: any) {
      notify(err.message || 'Could not generate questions')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    generate()
  }, [])

  return (
    <div className="page">
      <div className="page-title">
        <div>
          <StatusPill text="AI Interview Lab" />
          <h1>Interview Question Generator</h1>
          <p>Personalized behavioral, technical, case-study, and skill-gap probing questions.</p>
        </div>
      </div>

      <div className="studio-toolbar panel">
        <label>
          Target Role
          <input value={targetRole} onChange={(e) => setTargetRole(e.target.value)} />
        </label>
        <label>
          Company Context
          <input value={company} onChange={(e) => setCompany(e.target.value)} />
        </label>
        <button className="primary" onClick={generate} disabled={loading} style={{ alignSelf: 'end' }}>
          <Icon name="sparkles" size={14} /> {loading ? 'Generating...' : 'Generate questions'}
        </button>
      </div>

      {pack && (
        <div className="questions-grid">
          {pack.questions.map((q) => (
            <article className="panel question-card" key={q.id}>
              <div className="q-head">
                <span className="tpl-family">{q.round}</span>
                <span className="notif-skill">{q.focus_skill}</span>
                <small>{q.difficulty}</small>
              </div>
              <h3>{q.question}</h3>
              <div className="q-tip">
                <strong>STAR Coaching Tip:</strong> {q.coaching_tip}
              </div>
              <textarea
                rows={2}
                placeholder="Draft your STAR outline or talking points here..."
                value={notes[q.id] || ''}
                onChange={(e) => setNotes((n) => ({ ...n, [q.id]: e.target.value }))}
              />
            </article>
          ))}
        </div>
      )}
    </div>
  )
}

/* ---------------- RESUME SIMILARITY CHECKER ---------------- */

function ResumeSimilarityView({
  resumes,
  samples,
  notify,
}: {
  resumes: Resume[]
  samples: Resume[]
  notify: (msg: string) => void
}) {
  const allResumes = [...resumes, ...samples]
  const [resumeId, setResumeId] = useState<number>(resumes[0]?.id || samples[0]?.id || 0)
  const [jd, setJd] = useState(
    'We are hiring a Senior Product Designer skilled in Figma, Design Systems, UX Research, AI Prototyping, Accessibility, and Data Analysis to lead core SaaS workflows.',
  )
  const [sim, setSim] = useState<any>(null)
  const [loading, setLoading] = useState(false)

  const runCheck = async () => {
    setLoading(true)
    try {
      const res = await api.jobs.similarity({ job_description: jd, resume_id: resumeId })
      setSim(res.similarity)
    } catch (err: any) {
      notify(err.message || 'Similarity check failed')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (resumeId) runCheck()
  }, [resumeId])

  return (
    <div className="page">
      <div className="page-title">
        <div>
          <StatusPill text="Cosine & Ontology Similarity" />
          <h1>Resume Similarity Checker</h1>
          <p>Measure semantic TF-IDF alignment between any resume and a target job description.</p>
        </div>
      </div>

      <section className="panel" style={{ padding: 22 }}>
        <div className="form-section" style={{ marginTop: 0 }}>
          <label style={{ marginTop: 0 }}>
            Select Resume or Sample Resume
            <select value={resumeId} onChange={(e) => setResumeId(Number(e.target.value))}>
              {allResumes.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.is_sample ? '[Sample] ' : ''}
                  {r.title}
                </option>
              ))}
            </select>
          </label>
          <label>
            Target Job Description
            <textarea rows={5} value={jd} onChange={(e) => setJd(e.target.value)} />
          </label>
          <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
            <button className="primary" onClick={runCheck} disabled={loading}>
              <Icon name="layers" size={14} /> {loading ? 'Computing...' : 'Check similarity'}
            </button>
          </div>
        </div>
      </section>

      {sim && (
        <>
          <section className="intel-metrics">
            <article className="panel">
              <span>Overall Match Similarity</span>
              <strong>{sim.overall_similarity_pct}%</strong>
              <div><i style={{ width: `${sim.overall_similarity_pct}%` }} /></div>
            </article>
            <article className="panel">
              <span>Skill Ontology Ratio</span>
              <strong>{sim.skills_matched_count}/{sim.skills_total_count} skills</strong>
              <div><i style={{ width: `${Math.round((sim.skills_matched_count / Math.max(1, sim.skills_total_count)) * 100)}%` }} /></div>
            </article>
            <article className="panel">
              <span>TF-IDF Cosine Score</span>
              <strong>{sim.tfidf_cosine_pct}%</strong>
              <div><i style={{ width: `${sim.tfidf_cosine_pct}%` }} /></div>
            </article>
          </section>

          <section className="analysis-grid">
            <article className="panel">
              <h3>Matched vs. Missing Keywords</h3>
              <div className="kw-group" style={{ marginTop: 12 }}>
                <small>MATCHED</small>
                <div className="skill-tags">
                  {sim.matched_skills.map((s: string) => (
                    <span key={s}><Icon name="check" size={11} /> {s}</span>
                  ))}
                </div>
              </div>
              {sim.missing_skills.length > 0 && (
                <div className="kw-group" style={{ marginTop: 12 }}>
                  <small>MISSING</small>
                  <div className="skill-tags">
                    {sim.missing_skills.map((s: string) => (
                      <span className="missing" key={s}>Missing: {s}</span>
                    ))}
                  </div>
                </div>
              )}
            </article>

            <article className="panel">
              <h3>Quick Wins</h3>
              <ul className="plain-list" style={{ marginTop: 12 }}>
                {sim.quick_wins.map((w: string, i: number) => (
                  <li className="ok" key={i}><Icon name="sparkles" size={14} /> {w}</li>
                ))}
              </ul>
            </article>
          </section>
        </>
      )}
    </div>
  )
}
