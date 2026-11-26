import { useEffect, useState } from 'react'
import { api } from '@/api/client'
import type { Job } from '@/types'
import { Icon, StatusPill } from './Icon'

const SAMPLE_JD = `Senior Applied AI & Product Engineer (Remote)
We are seeking a Senior Engineer with 5+ years of experience building LLM workflows, RAG semantic search pipelines, Python FastAPI services, and TypeScript/React interfaces.
Responsibilities:
- Architect hybrid vector retrieval and NLP evaluation harnesses cutting hallucination rates by 30%.
- Partner with product designers and data analysts using SQL and A/B testing to ship high-retention features.
Nice to have: Docker, Kubernetes, MLOps, Next.js.
Compensation: $180k - $225k base + equity.`

export function JobsSection({
  page,
  notify,
  navigate,
}: {
  page: string
  notify: (msg: string) => void
  navigate: (page: string) => void
}) {
  if (page === 'Job Description Analyzer') {
    return <JobDescriptionAnalyzerView notify={notify} />
  }
  if (page === 'Job Classification') {
    return <JobClassificationView notify={notify} />
  }
  return <JobsBoardView page={page} notify={notify} navigate={navigate} />
}

function JobsBoardView({
  page,
  notify,
  navigate,
}: {
  page: string
  notify: (msg: string) => void
  navigate: (page: string) => void
}) {
  const [jobs, setJobs] = useState<Job[]>([])
  const [loading, setLoading] = useState(true)
  const [query, setQuery] = useState('')
  const [location, setLocation] = useState('')
  const [workMode, setWorkMode] = useState('All')
  const [seniority, setSeniority] = useState('All')
  const [minSalary, setMinSalary] = useState(0)
  const [selectedJob, setSelectedJob] = useState<Job | null>(null)

  const loadJobs = async () => {
    setLoading(true)
    try {
      const res = await api.jobs.list({
        q: query,
        location,
        work_mode: workMode === 'All' ? '' : workMode,
        seniority: seniority === 'All' ? '' : seniority,
        min_salary: minSalary,
        saved_only: page === 'Saved Jobs',
      })
      let items = res.jobs
      if (page === 'Job Recommendations') {
        items = items.filter((j) => j.match >= 70)
      }
      setJobs(items)
      setSelectedJob((prev) => items.find((x) => x.id === prev?.id) || items[0] || null)
    } catch (err: any) {
      notify(err.message || 'Could not load jobs')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadJobs()
  }, [page, workMode, seniority, minSalary])

  const handleToggleSave = async (job: Job) => {
    try {
      const res = await api.jobs.toggleSave(job.id)
      setJobs((prev) =>
        prev
          .map((item) => (item.id === job.id ? { ...item, saved: res.saved } : item))
          .filter((item) => (page === 'Saved Jobs' ? item.saved : true)),
      )
      notify(res.saved ? `Saved ${job.role} at ${job.company}` : `Removed ${job.company} from saved jobs`)
    } catch (err: any) {
      notify(err.message || 'Could not update saved job')
    }
  }

  const handleTrackApplication = async (job: Job) => {
    try {
      await api.applications.create({
        job_id: job.id,
        company: job.company,
        role: job.role,
        status: 'Applied',
        match_score: job.match,
        notes: `Applied via NEXORA (${job.match}% semantic match). Missing skills to address: ${job.missing_skills.join(', ') || 'None'}`,
        next_step: 'Follow up in 5 business days',
      })
      notify(`Added ${job.company} — ${job.role} to Application Tracker`)
    } catch (err: any) {
      notify(err.message || 'Could not add application')
    }
  }

  return (
    <div className="page">
      <div className="page-title">
        <div>
          <StatusPill text="TF-IDF + Skill Ontology Match" />
          <h1>{page}</h1>
          <p>AI-ranked roles scored dynamically against your active resume in SQLite.</p>
        </div>
        <button className="secondary" onClick={() => navigate('Application Tracker')}>
          <Icon name="briefcase" size={15} /> Open Application Tracker
        </button>
      </div>

      <form
        className="job-search"
        onSubmit={(e) => {
          e.preventDefault()
          loadJobs()
        }}
      >
        <label>
          <Icon name="search" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search role, skill (e.g. Python, Figma, NLP), or company"
          />
        </label>
        <label>
          <Icon name="location" />
          <input
            value={location}
            onChange={(e) => setLocation(e.target.value)}
            placeholder="Remote, San Francisco, New York..."
          />
        </label>
        <button className="primary" type="submit">
          Search jobs
        </button>
      </form>

      <div className="filter-row">
        {['All', 'Remote', 'Hybrid'].map((wm) => (
          <button
            key={wm}
            className={workMode === wm ? 'active-chip' : ''}
            onClick={() => setWorkMode(wm)}
          >
            {wm === 'All' ? 'All work modes' : wm}
          </button>
        ))}
        {['Senior', 'Staff'].map((sen) => (
          <button
            key={sen}
            className={seniority === sen ? 'active-chip' : ''}
            onClick={() => setSeniority(seniority === sen ? 'All' : sen)}
          >
            {sen}+ level
          </button>
        ))}
        <button
          className={minSalary >= 180000 ? 'active-chip' : ''}
          onClick={() => setMinSalary(minSalary >= 180000 ? 0 : 180000)}
        >
          $180k+
        </button>
        <span>{loading ? 'Scoring...' : `${jobs.length} matched roles`}</span>
      </div>

      <div className="jobs-layout">
        <section className="job-list">
          {!loading && jobs.length === 0 ? (
            <div className="empty panel">
              <div>
                <Icon name="bookmark" size={28} />
              </div>
              <h3>{page === 'Saved Jobs' ? 'No saved roles yet' : 'No matching roles found'}</h3>
              <p>Try clearing filters or save roles from Discover Jobs to compare them here.</p>
            </div>
          ) : (
            jobs.map((j, i) => (
              <article
                className={`job-card panel ${selectedJob?.id === j.id ? 'selected-job' : ''}`}
                key={j.id}
                onClick={() => setSelectedJob(j)}
                style={{ cursor: 'pointer' }}
              >
                <div className="job-card-top">
                  <span className={`company big c${i % 3}`}>{j.logo}</span>
                  <div>
                    <h3>{j.role}</h3>
                    <p>
                      {j.company} <b>{j.work_mode}</b>
                    </p>
                  </div>
                  <button
                    className={j.saved ? 'saved' : ''}
                    aria-label="Save job"
                    onClick={(e) => {
                      e.stopPropagation()
                      handleToggleSave(j)
                    }}
                  >
                    <Icon name="bookmark" />
                  </button>
                </div>
                <div className="job-meta">
                  <span>
                    <Icon name="location" size={14} />
                    {j.location}
                  </span>
                  <span>
                    <Icon name="briefcase" size={14} />
                    {j.salary}
                  </span>
                  <span className="source">{j.source}</span>
                </div>
                <p className="job-desc-snippet">{j.description}</p>
                <div className="skill-tags">
                  {j.matched_skills.map((x) => (
                    <span key={x}>
                      <Icon name="check" size={12} />
                      {x}
                    </span>
                  ))}
                  {j.missing_skills.map((x) => (
                    <span className="missing" key={x}>
                      Missing: {x}
                    </span>
                  ))}
                </div>
                <div className="job-footer">
                  <div className="match-score">
                    <strong>{j.match}%</strong>
                    <span>semantic match</span>
                    <div>
                      <i style={{ width: `${j.match}%` }} />
                    </div>
                  </div>
                  <div style={{ display: 'flex', gap: 8 }}>
                    <button
                      className="secondary"
                      onClick={(e) => {
                        e.stopPropagation()
                        handleTrackApplication(j)
                      }}
                    >
                      <Icon name="plus" size={14} /> Track application
                    </button>
                    <a
                      href={j.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="secondary"
                      style={{ textDecoration: 'none' }}
                      onClick={(e) => e.stopPropagation()}
                    >
                      Listing <Icon name="external" size={13} />
                    </a>
                  </div>
                </div>
              </article>
            ))
          )}
        </section>

        <aside className="match-insight panel">
          <div className="insight-glow">
            <Icon name="sparkles" size={23} />
          </div>
          <span>EXPLAINABLE AI</span>
          <h3>
            {selectedJob
              ? `Why ${selectedJob.company} matches (${selectedJob.match}%)`
              : 'Why these jobs match you'}
          </h3>
          <p>
            {selectedJob
              ? `Role: ${selectedJob.role} (${selectedJob.role_family})`
              : 'Select any job card to inspect TF-IDF similarity and ontology alignment.'}
          </p>
          {(selectedJob?.reasons || []).map((r, idx) => (
            <div className="reason" key={r.title}>
              <i>0{idx + 1}</i>
              <div>
                <strong>{r.title}</strong>
                <span>{r.detail}</span>
              </div>
            </div>
          ))}
          <button onClick={() => navigate('Skill Gap Analysis')}>
            Close missing skills in Action Plan <Icon name="arrow" size={15} />
          </button>
        </aside>
      </div>
    </div>
  )
}

function JobDescriptionAnalyzerView({ notify }: { notify: (msg: string) => void }) {
  const [jd, setJd] = useState(SAMPLE_JD)
  const [result, setResult] = useState<any>(null)
  const [loading, setLoading] = useState(false)

  const runAnalyze = async () => {
    setLoading(true)
    try {
      const res = await api.jobs.analyzeJd(jd)
      setResult(res.analysis)
    } catch (err: any) {
      notify(err.message || 'Analysis failed')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    runAnalyze()
  }, [])

  return (
    <div className="page">
      <div className="page-title">
        <div>
          <StatusPill text="Role Intelligence NLP" />
          <h1>Job Description Analyzer</h1>
          <p>
            Paste any job description to extract core requirements, nice-to-have
            skills, outcomes, and your resume match score.
          </p>
        </div>
      </div>

      <section className="panel" style={{ padding: 22 }}>
        <div className="form-section" style={{ marginTop: 0 }}>
          <label style={{ marginTop: 0 }}>
            Job Description Text
            <textarea
              rows={6}
              value={jd}
              onChange={(e) => setJd(e.target.value)}
            />
          </label>
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10 }}>
            <button className="primary" onClick={runAnalyze} disabled={loading}>
              <Icon name="sparkles" size={15} /> {loading ? 'Analyzing...' : 'Analyze Job Description'}
            </button>
          </div>
        </div>
      </section>

      {result && (
        <>
          <section className="intel-metrics">
            <article className="panel">
              <span>Core Skills Detected</span>
              <strong>{result.core_skills.length}</strong>
              <div>
                <i style={{ width: `${Math.min(100, result.core_skills.length * 10)}%` }} />
              </div>
            </article>
            <article className="panel">
              <span>Salary Band Extracted</span>
              <strong>{result.salary_detected}</strong>
              <div>
                <i style={{ width: '85%' }} />
              </div>
            </article>
            <article className="panel">
              <span>Your Resume Match</span>
              <strong>{result.match_against_resume?.match ?? 78}%</strong>
              <div>
                <i style={{ width: `${result.match_against_resume?.match ?? 78}%` }} />
              </div>
            </article>
          </section>

          <section className="analysis-grid">
            <article className="panel">
              <div className="panel-head">
                <div>
                  <h3>Extracted Requirements</h3>
                  <p>
                    {result.classification.role_family.label} · {result.classification.seniority.label} · {result.classification.work_mode}
                  </p>
                </div>
              </div>
              <div className="kw-group" style={{ marginTop: 14 }}>
                <small>CORE REQUIRED SKILLS</small>
                <div className="skill-tags">
                  {result.core_skills.map((s: string) => (
                    <span key={s}>
                      <Icon name="check" size={11} /> {s}
                    </span>
                  ))}
                </div>
              </div>
              {result.nice_to_have.length > 0 && (
                <div className="kw-group" style={{ marginTop: 14 }}>
                  <small>NICE TO HAVE</small>
                  <div className="skill-tags">
                    {result.nice_to_have.map((s: string) => (
                      <span key={s}>{s}</span>
                    ))}
                  </div>
                </div>
              )}
              {result.match_against_resume?.missing_skills?.length > 0 && (
                <div className="kw-group" style={{ marginTop: 14 }}>
                  <small>YOUR MISSING SKILLS FOR THIS JD</small>
                  <div className="skill-tags">
                    {result.match_against_resume.missing_skills.map((s: string) => (
                      <span className="missing" key={s}>Missing: {s}</span>
                    ))}
                  </div>
                </div>
              )}
            </article>

            <article className="panel">
              <div className="panel-head">
                <div>
                  <h3>Key Role Outcomes</h3>
                  <p>Responsibilities extracted via NLP</p>
                </div>
              </div>
              <ul className="plain-list" style={{ marginTop: 14 }}>
                {result.key_outcomes.map((o: string, i: number) => (
                  <li className="ok" key={i}>
                    <Icon name="target" size={14} /> {o}
                  </li>
                ))}
              </ul>
            </article>
          </section>
        </>
      )}
    </div>
  )
}

function JobClassificationView({ notify }: { notify: (msg: string) => void }) {
  const [jd, setJd] = useState(SAMPLE_JD)
  const [cls, setCls] = useState<any>(null)
  const [loading, setLoading] = useState(false)

  const runClassify = async () => {
    setLoading(true)
    try {
      const res = await api.jobs.classifyJd(jd)
      setCls(res.classification)
    } catch (err: any) {
      notify(err.message || 'Classification failed')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    runClassify()
  }, [])

  return (
    <div className="page">
      <div className="page-title">
        <div>
          <StatusPill text="Multi-Label NLP Classifier" />
          <h1>Job Classification</h1>
          <p>
            Automatically classify role family, seniority tier, work mode,
            industry domain, and growth trajectory.
          </p>
        </div>
      </div>

      <section className="panel" style={{ padding: 22 }}>
        <div className="form-section" style={{ marginTop: 0 }}>
          <label style={{ marginTop: 0 }}>
            Paste Job Posting Text
            <textarea rows={5} value={jd} onChange={(e) => setJd(e.target.value)} />
          </label>
          <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
            <button className="primary" onClick={runClassify} disabled={loading}>
              <Icon name="brain" size={15} /> {loading ? 'Classifying...' : 'Classify Role'}
            </button>
          </div>
        </div>
      </section>

      {cls && (
        <>
          <section className="intel-metrics">
            <article className="panel">
              <span>Predicted Role Family</span>
              <strong>{cls.role_family.label}</strong>
              <div>
                <i style={{ width: `${cls.role_family.confidence}%` }} />
              </div>
            </article>
            <article className="panel">
              <span>Seniority Level ({cls.seniority.confidence}% conf.)</span>
              <strong>{cls.seniority.label}</strong>
              <div>
                <i style={{ width: `${cls.seniority.confidence}%` }} />
              </div>
            </article>
            <article className="panel">
              <span>Work Mode &amp; Domain</span>
              <strong>
                {cls.work_mode} · {cls.growth_potential} Growth
              </strong>
              <div>
                <i style={{ width: '88%' }} />
              </div>
            </article>
          </section>

          <section className="panel" style={{ padding: 22, marginTop: 14 }}>
            <div className="panel-head">
              <div>
                <h3>Role Family Confidence Distribution</h3>
                <p>Domain detected: {cls.domain} · {cls.detected_skills_count} skills matched</p>
              </div>
            </div>
            <div className="bars">
              {cls.family_distribution.map((row: { family: string; confidence: number }) => (
                <div className="bar-row" key={row.family} style={{ gridTemplateColumns: '160px 1fr 48px' }}>
                  <span>{row.family}</span>
                  <div>
                    <i style={{ width: `${row.confidence}%` }} />
                  </div>
                  <strong>{row.confidence}%</strong>
                </div>
              ))}
            </div>
          </section>
        </>
      )}
    </div>
  )
}
