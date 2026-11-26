import { useMemo, useState } from 'react'
import type { DashboardData, User } from '@/types'
import { Icon, ScoreRing, StatusPill } from './Icon'

function DynamicLineChart({
  labels,
  values,
}: {
  labels: string[]
  values: number[]
}) {
  const maxVal = Math.max(8, ...values, 12)
  const width = 650
  const height = 165
  const points = useMemo(() => {
    const count = Math.max(2, values.length)
    return values.map((v, idx) => {
      const x = (idx / (count - 1)) * width
      const y = height - 15 - (v / maxVal) * (height - 30)
      return { x: Math.round(x), y: Math.round(y), val: v, label: labels[idx] || '' }
    })
  }, [labels, values, maxVal])

  const pathD = useMemo(() => {
    if (!points.length) return ''
    return points.reduce((acc, pt, i) => {
      if (i === 0) return `M${pt.x} ${pt.y}`
      const prev = points[i - 1]
      const cx = Math.round((prev.x + pt.x) / 2)
      return `${acc} C${cx} ${prev.y} ${cx} ${pt.y} ${pt.x} ${pt.y}`
    }, '')
  }, [points])

  const areaD = pathD ? `${pathD} L${width} 180 L0 180Z` : ''

  return (
    <div className="line-chart">
      <div className="chart-y">
        <span>{maxVal}</span>
        <span>{Math.round(maxVal * 0.66)}</span>
        <span>{Math.round(maxVal * 0.33)}</span>
        <span>0</span>
      </div>
      <svg
        viewBox="0 0 650 180"
        preserveAspectRatio="none"
        role="img"
        aria-label="Applications over time"
      >
        <defs>
          <linearGradient id="activityFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#526D82" stopOpacity=".24" />
            <stop offset="1" stopColor="#526D82" stopOpacity="0" />
          </linearGradient>
        </defs>
        {[15, 65, 115, 165].map((y) => (
          <line
            key={y}
            x1="0"
            y1={y}
            x2="650"
            y2={y}
            stroke="#e9ebf2"
            strokeDasharray="4 6"
          />
        ))}
        {areaD && <path d={areaD} fill="url(#activityFill)" />}
        {pathD && (
          <path
            d={pathD}
            fill="none"
            stroke="#526D82"
            strokeWidth="3"
            strokeLinecap="round"
          />
        )}
        {points.map((pt, i) => (
          <g className="chart-point" key={`${pt.label}-${i}`}>
            <circle cx={pt.x} cy={pt.y} r="10" fill="transparent" />
            <circle
              cx={pt.x}
              cy={pt.y}
              r="4.5"
              fill="white"
              stroke="#526D82"
              strokeWidth="3"
            />
            <title>
              {pt.label}: {pt.val} applications
            </title>
          </g>
        ))}
      </svg>
      <div className="chart-x">
        {labels.map((lbl, idx) => (
          <span key={`${lbl}-${idx}`}>{lbl}</span>
        ))}
      </div>
    </div>
  )
}

function getGreeting(): string {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  if (hour < 17) return 'Good afternoon'
  return 'Good evening'
}

export function OverviewDashboard({
  user,
  data,
  navigate,
}: {
  user: User
  data: DashboardData | null
  navigate: (page: string) => void
}) {
  const [range, setRange] = useState<'6m' | 'year'>('6m')

  const activeUser = data?.user || user
  const firstName = (activeUser.full_name || 'Member').trim().split(/\s+/)[0]
  const targetRole = activeUser.target_role || 'your target role'
  const metrics = data?.metrics || {
    career_ready: 78,
    ats_score: 82,
    jobs_discovered: 14,
    recommended_jobs: 8,
    avg_skills_match: 76,
    total_applications: 0,
    unread_notifications: 0,
  }
  const activitySeries = data?.activity?.[range] || {
    labels: ['Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov'],
    values: [1, 2, 2, 3, 3, 4],
    total: 15,
  }
  const pipeline = data?.pipeline || [
    { name: 'Applied', count: 0, color: '#526D82' },
    { name: 'Screening', count: 0, color: '#9DB2BF' },
    { name: 'Interview', count: 0, color: '#27374D' },
    { name: 'Offer', count: 0, color: '#6F8C80' },
  ]
  const maxPipe = Math.max(4, ...pipeline.map((p) => p.count))
  const skillsDemand = data?.skills_in_demand || []
  const topMatches = data?.top_matches || []
  const careerPath = data?.career_path

  return (
    <div className="page dashboard">
      <section className="welcome">
        <div>
          <div className="welcome-tag">
            <Icon name="sparkles" size={14} /> AI CAREER COPILOT
          </div>
          <h1>
            {getGreeting()}, {firstName}.
          </h1>
          <p>
            Welcome back, <strong>{activeUser.full_name}</strong>. Your
            workspace is tuned for <strong>{targetRole}</strong> roles.
          </p>
          <div className="welcome-actions">
            <button
              className="primary"
              onClick={() => navigate('Discover Jobs')}
            >
              Explore matched jobs <Icon name="arrow" />
            </button>
            <button
              className="secondary"
              onClick={() => navigate('Resume Analyzer')}
            >
              Analyze resume
            </button>
          </div>
        </div>
        <div className="career-orbit">
          <div className="orbit one" />
          <div className="orbit two" />
          <ScoreRing value={metrics.career_ready} label="Career ready" />
          <span className="float-chip chip-a">
            <Icon name="trend" size={15} /> ATS {metrics.ats_score}/100
          </span>
          <span className="float-chip chip-b">
            <Icon name="sparkles" size={15} /> {metrics.recommended_jobs} strong matches
          </span>
        </div>
      </section>

      <div className="section-heading">
        <div>
          <h2>Your career intelligence at a glance</h2>
          <p>Live NLP metrics calculated from your active resume and database records</p>
        </div>
        <StatusPill text="Live SQLite · NLP" />
      </div>

      <section className="metric-grid">
        <article className="metric ats" onClick={() => navigate('Resume Analyzer')} style={{ cursor: 'pointer' }}>
          <div className="metric-icon">
            <Icon name="file" />
          </div>
          <div>
            <span>Resume ATS score</span>
            <strong>
              {metrics.ats_score}
              <small>/100</small>
            </strong>
            <em>
              {metrics.ats_score >= 85
                ? 'Excellent compatibility'
                : metrics.ats_score >= 70
                  ? 'Strong foundation'
                  : 'Needs optimization'}
            </em>
          </div>
          <ScoreRing value={metrics.ats_score} label="ATS" small />
        </article>
        <article className="metric" onClick={() => navigate('Discover Jobs')} style={{ cursor: 'pointer' }}>
          <div className="metric-icon blue">
            <Icon name="search" />
          </div>
          <span>Jobs discovered</span>
          <strong>{metrics.jobs_discovered}</strong>
          <em>
            <b>Live</b> NLP semantic index
          </em>
        </article>
        <article className="metric" onClick={() => navigate('Job Recommendations')} style={{ cursor: 'pointer' }}>
          <div className="metric-icon violet">
            <Icon name="sparkles" />
          </div>
          <span>Recommended jobs</span>
          <strong>{metrics.recommended_jobs}</strong>
          <em>
            <b>75%+</b> semantic match score
          </em>
        </article>
        <article className="metric" onClick={() => navigate('Skill Gap Analysis')} style={{ cursor: 'pointer' }}>
          <div className="metric-icon pink">
            <Icon name="target" />
          </div>
          <span>Target role readiness</span>
          <strong>{metrics.avg_skills_match}%</strong>
          <em>
            <b>NLP</b> skill gap benchmark
          </em>
        </article>
      </section>

      <section className="dash-grid">
        <article className="panel activity">
          <div className="panel-head">
            <div>
              <h3>Application activity</h3>
              <p>Pipeline momentum over time</p>
            </div>
            <div className="segmented">
              {[
                { key: '6m' as const, label: '6 months' },
                { key: 'year' as const, label: 'Year' },
              ].map((x) => (
                <button
                  className={range === x.key ? 'active' : ''}
                  onClick={() => setRange(x.key)}
                  key={x.key}
                >
                  {x.label}
                </button>
              ))}
            </div>
          </div>
          <div className="activity-total">
            <strong>{activitySeries.total}</strong>
            <span>
              Tracked milestones <b>{metrics.total_applications} active</b>
            </span>
          </div>
          <DynamicLineChart
            labels={activitySeries.labels}
            values={activitySeries.values}
          />
        </article>

        <article className="panel pipeline">
          <div className="panel-head">
            <div>
              <h3>Application pipeline</h3>
              <p>Your live application status</p>
            </div>
            <button
              className="icon-plain"
              onClick={() => navigate('Application Tracker')}
              aria-label="Open tracker"
            >
              <Icon name="more" />
            </button>
          </div>
          {pipeline.map((row) => (
            <div className="pipeline-row" key={row.name}>
              <div>
                <span>
                  <i style={{ background: row.color }} />
                  {row.name}
                </span>
                <strong>{row.count}</strong>
              </div>
              <div className="progress">
                <i
                  style={{
                    width: `${Math.min(100, Math.round((row.count / maxPipe) * 100))}%`,
                    background: row.color,
                  }}
                />
              </div>
            </div>
          ))}
          <button
            className="panel-link"
            onClick={() => navigate('Application Tracker')}
          >
            Open application tracker <Icon name="arrow" size={15} />
          </button>
        </article>

        <article className="panel demand">
          <div className="panel-head">
            <div>
              <h3>Skills readiness</h3>
              <p>For {targetRole}</p>
            </div>
            <button
              className="text-link"
              onClick={() => navigate('Skill Gap Analysis')}
            >
              Action plan
            </button>
          </div>
          <div className="bars">
            {skillsDemand.map((s, i) => (
              <div className="bar-row" key={s.name}>
                <span title={s.name}>{s.name}</span>
                <div>
                  <i
                    style={{
                      width: `${s.value}%`,
                      animationDelay: `${i * 0.08}s`,
                      opacity: s.present ? 1 : 0.45,
                    }}
                  />
                </div>
                <strong>{s.value}%</strong>
              </div>
            ))}
          </div>
        </article>

        <article className="panel matches">
          <div className="panel-head">
            <div>
              <h3>Top job matches</h3>
              <p>Best TF-IDF + skill matches for {firstName}</p>
            </div>
            <button
              className="text-link"
              onClick={() => navigate('Job Recommendations')}
            >
              View all
            </button>
          </div>
          {topMatches.map((j, i) => (
            <div
              className="match-row"
              key={j.id}
              onClick={() => navigate('Discover Jobs')}
              style={{ cursor: 'pointer' }}
            >
              <span className={`company c${i % 3}`}>{j.logo}</span>
              <div>
                <strong>{j.role}</strong>
                <span>
                  {j.company} · {j.location}
                </span>
              </div>
              <div className="match-bar">
                <i style={{ width: `${j.match}%` }} />
              </div>
              <b>{j.match}%</b>
            </div>
          ))}
        </article>
      </section>

      <section className="growth-card">
        <div className="growth-icon">
          <Icon name="trend" size={24} />
        </div>
        <div>
          <span>CAREER GROWTH PATH</span>
          <h3>
            Progressing toward {careerPath?.next_tier || targetRole}
          </h3>
          <p>
            Complete milestones in Career Intelligence &rarr; Skill Gap Analysis
            to reach {careerPath?.readiness_pct || metrics.avg_skills_match}%+
            readiness.
          </p>
        </div>
        <div className="growth-progress">
          <div>
            <span>Current readiness</span>
            <strong>{careerPath?.readiness_pct || metrics.avg_skills_match}%</strong>
          </div>
          <div className="milestone-track">
            <i style={{ width: `${careerPath?.readiness_pct || 72}%` }} />
            <b className="m1" />
            <b className="m2" />
            <b className="m3" />
          </div>
          <div className="milestones">
            {(careerPath?.ladder || ['Mid', 'Senior', 'Staff', 'Lead'])
              .slice(0, 3)
              .map((tier) => (
                <span key={tier}>{tier.replace('Product ', '')}</span>
              ))}
          </div>
        </div>
        <button
          className="secondary"
          onClick={() => navigate('Skill Gap Analysis')}
        >
          Open Action Plan
        </button>
      </section>
    </div>
  )
}
