import { useCallback, useEffect, useMemo, useState } from 'react'
import { api, clearStoredToken, getStoredToken } from '@/api/client'
import { CareerIntelligence } from '@/components/CareerIntelligence'
import { ChatPage } from '@/components/ChatPage'
import { Icon, type IconName } from '@/components/Icon'
import { JobsSection } from '@/components/JobsSection'
import { LandingPage } from '@/components/LandingAndAuth'
import { NotificationCenter } from '@/components/NotificationCenter'
import { OverviewDashboard } from '@/components/OverviewDashboard'
import { ResumeStudio } from '@/components/ResumeStudio'
import { SettingsPage } from '@/components/SettingsPage'
import { TrackerPage } from '@/components/TrackerPage'
import type {
  DashboardData,
  NotificationItem,
  Resume,
  ResumeTemplate,
  User,
} from '@/types'

const navigation: { group: string; items: [string, IconName][] }[] = [
  { group: 'Workspace', items: [['Overview Dashboard', 'grid']] },
  {
    group: 'AI Resume Studio',
    items: [
      ['Create Resume', 'file'],
      ['Resume Templates', 'layers'],
      ['Resume Analyzer', 'target'],
      ['Resume Summarization', 'sparkles'],
      ['Resume Comparison', 'chart'],
      ['AI Resume Enhancement', 'wand'],
    ],
  },
  {
    group: 'Job Intelligence',
    items: [
      ['Discover Jobs', 'search'],
      ['Job Description Analyzer', 'file'],
      ['Job Classification', 'brain'],
      ['Job Recommendations', 'sparkles'],
      ['Saved Jobs', 'bookmark'],
    ],
  },
  {
    group: 'Career Intelligence',
    items: [
      ['Skill Gap Analysis', 'chart'],
      ['Trending Skills', 'trend'],
      ['Career Path Prediction', 'target'],
      ['AI Career Chatbot', 'message'],
      ['Interview Question Generator', 'sparkles'],
      ['Resume Similarity Checker', 'layers'],
    ],
  },
]

function App() {
  const [booting, setBooting] = useState(true)
  const [user, setUser] = useState<User | null>(null)
  const [active, setActive] = useState('Overview Dashboard')
  const [mobileOpen, setMobileOpen] = useState(false)
  const [notice, setNotice] = useState('')
  const [searchOpen, setSearchOpen] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState<
    { type: string; title: string; subtitle: string; page: string }[]
  >([])
  const [notifOpen, setNotifOpen] = useState(false)

  // Live backend state
  const [dashboard, setDashboard] = useState<DashboardData | null>(null)
  const [resumes, setResumes] = useState<Resume[]>([])
  const [samples, setSamples] = useState<Resume[]>([])
  const [templates, setTemplates] = useState<ResumeTemplate[]>([])
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const [unreadCount, setUnreadCount] = useState(0)

  const notify = useCallback((text: string) => {
    setNotice(text)
    window.setTimeout(() => setNotice(''), 3200)
  }, [])

  const loadWorkspaceData = useCallback(async () => {
    try {
      const [dashRes, resRes, sampRes, tplRes, notifRes] = await Promise.all([
        api.dashboard(),
        api.resumes.list(),
        api.samples.list(),
        api.templates.list(),
        api.notifications.list(),
      ])
      setDashboard(dashRes)
      setUser(dashRes.user)
      setResumes(resRes.resumes)
      setSamples(sampRes.samples)
      setTemplates(tplRes.templates)
      setNotifications(notifRes.notifications)
      setUnreadCount(notifRes.unread_count)
    } catch (err: any) {
      notify(err.message || 'Could not sync workspace data')
    }
  }, [notify])

  const refreshNotifications = useCallback(async () => {
    try {
      const res = await api.notifications.list()
      setNotifications(res.notifications)
      setUnreadCount(res.unread_count)
    } catch {
      // ignore
    }
  }, [])

  useEffect(() => {
    const token = getStoredToken()
    if (!token) {
      setBooting(false)
      return
    }
    api.auth
      .me()
      .then((res) => {
        setUser(res.user)
      })
      .catch(() => {
        clearStoredToken()
      })
      .finally(() => setBooting(false))
  }, [])

  useEffect(() => {
    if (user) {
      loadWorkspaceData()
    }
  }, [user?.id])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setSearchOpen((v) => !v)
      } else if (e.key === 'Escape') {
        setSearchOpen(false)
        setNotifOpen(false)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  useEffect(() => {
    if (!searchOpen || !searchQuery.trim()) {
      setSearchResults([])
      return
    }
    const timer = window.setTimeout(() => {
      api
        .search(searchQuery.trim())
        .then((res) => setSearchResults(res.results))
        .catch(() => {})
    }, 180)
    return () => window.clearTimeout(timer)
  }, [searchQuery, searchOpen])

  const navigate = useCallback((page: string) => {
    setActive(page)
    setMobileOpen(false)
    setSearchOpen(false)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }, [])

  const handleLogout = async () => {
    try {
      await api.auth.logout()
    } catch {
      // ignore
    }
    clearStoredToken()
    setUser(null)
    setDashboard(null)
    setActive('Overview Dashboard')
  }

  const title = active === 'Overview Dashboard' ? 'Overview' : active

  const section = useMemo(() => {
    if (!user) return null
    if (active === 'Overview Dashboard') {
      return <OverviewDashboard user={user} data={dashboard} navigate={navigate} />
    }
    if (navigation[1].items.some((x) => x[0] === active)) {
      return (
        <ResumeStudio
          page={active}
          user={user}
          resumes={resumes}
          samples={samples}
          templates={templates}
          onResumesChanged={loadWorkspaceData}
          notify={notify}
          navigate={navigate}
        />
      )
    }
    if (navigation[2].items.some((x) => x[0] === active)) {
      return <JobsSection page={active} notify={notify} navigate={navigate} />
    }
    if (active === 'AI Career Chatbot') {
      return <ChatPage user={user} notify={notify} />
    }
    if (navigation[3].items.some((x) => x[0] === active)) {
      return (
        <CareerIntelligence
          page={active}
          user={user}
          resumes={resumes}
          samples={samples}
          notify={notify}
        />
      )
    }
    if (active === 'Application Tracker') {
      return <TrackerPage notify={notify} onChanged={loadWorkspaceData} />
    }
    return (
      <SettingsPage
        user={user}
        onUserUpdated={(updated) => {
          setUser(updated)
          loadWorkspaceData()
        }}
        onLogout={handleLogout}
        notify={notify}
      />
    )
  }, [active, user, dashboard, resumes, samples, templates, loadWorkspaceData, navigate, notify])

  if (booting) {
    return (
      <div className="boot-screen">
        <div className="boot-card">
          <Icon name="sparkles" size={26} />
          <strong>NEXORA</strong>
          <span>Loading your career workspace...</span>
        </div>
      </div>
    )
  }

  if (!user) {
    return (
      <LandingPage
        onAuthenticated={(loggedUser) => {
          setUser(loggedUser)
          setActive('Overview Dashboard')
        }}
      />
    )
  }

  const initials = (user.full_name || 'NX')
    .split(/\s+/)
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase()

  const recommendedCount = dashboard?.metrics?.recommended_jobs ?? 0

  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileOpen ? 'open' : ''}`}>
        <div className="brand">
          <span>
            <Icon name="sparkles" size={21} />
          </span>
          <div>
            <strong>NEXORA</strong>
            <small>AI CAREER INTELLIGENCE</small>
          </div>
          <button className="close-menu" onClick={() => setMobileOpen(false)}>
            <Icon name="close" />
          </button>
        </div>

        <nav>
          {navigation.map((group) => (
            <div className="nav-group" key={group.group}>
              <p>{group.group}</p>
              {group.items.map(([label, icon]) => (
                <button
                  className={active === label ? 'active' : ''}
                  onClick={() => navigate(label)}
                  key={label}
                >
                  <Icon name={icon} />
                  <span>{label}</span>
                  {label === 'Job Recommendations' && recommendedCount > 0 && (
                    <b>{recommendedCount}</b>
                  )}
                </button>
              ))}
            </div>
          ))}
          <div className="nav-group">
            <p>Manage</p>
            <button
              className={active === 'Application Tracker' ? 'active' : ''}
              onClick={() => navigate('Application Tracker')}
            >
              <Icon name="briefcase" />
              <span>Application Tracker</span>
            </button>
            <button
              className={active === 'Settings & Profile' ? 'active' : ''}
              onClick={() => navigate('Settings & Profile')}
            >
              <Icon name="settings" />
              <span>Settings &amp; Profile</span>
            </button>
          </div>
        </nav>

        <button
          className="user-profile"
          onClick={() => navigate('Settings & Profile')}
          title="Open Settings & Profile"
        >
          <span>{initials}</span>
          <div>
            <strong>{user.full_name}</strong>
            <small>{user.plan || 'Pro Member'}</small>
          </div>
          <Icon name="more" />
        </button>
      </aside>

      {mobileOpen && (
        <button
          className="sidebar-overlay"
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <main className="main">
        <header className="topbar">
          <div className="topbar-left">
            <button className="menu-button" onClick={() => setMobileOpen(true)}>
              <Icon name="menu" />
            </button>
            <div className="breadcrumb">
              <span>Workspace</span>
              <Icon name="chevron" size={13} />
              <strong>{title}</strong>
            </div>
          </div>

          <div className="topbar-actions">
            <button
              className="search-button"
              onClick={() => setSearchOpen(!searchOpen)}
            >
              <Icon name="search" />
              <span>Search NEXORA</span>
              <kbd>⌘ K</kbd>
            </button>

            <button
              className="icon-button notif-trigger"
              onClick={() => setNotifOpen((v) => !v)}
              aria-label="Notifications"
            >
              <Icon name="bell" />
              {unreadCount > 0 && <span className="notif-count-badge">{unreadCount}</span>}
            </button>

            <button
              className="quick-button"
              onClick={() => navigate('Create Resume')}
            >
              <Icon name="plus" /> Create
            </button>
          </div>
        </header>

        {searchOpen && (
          <div className="global-search-wrap panel">
            <div className="global-search-bar">
              <Icon name="search" />
              <input
                autoFocus
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search jobs, resumes, sample resumes, courses..."
              />
              <kbd>ESC</kbd>
            </div>
            {searchResults.length > 0 && (
              <div className="global-search-results">
                {searchResults.map((r, i) => (
                  <button
                    key={i}
                    onClick={() => {
                      navigate(r.page)
                      setSearchQuery('')
                    }}
                  >
                    <span className="tpl-family">{r.type}</span>
                    <div>
                      <strong>{r.title}</strong>
                      <small>{r.subtitle}</small>
                    </div>
                    <Icon name="arrow" size={14} />
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        <NotificationCenter
          open={notifOpen}
          onClose={() => setNotifOpen(false)}
          notifications={notifications}
          unreadCount={unreadCount}
          onRefresh={refreshNotifications}
          notify={notify}
          navigate={navigate}
        />

        {section}
      </main>

      {notice && (
        <div className="toast">
          <span>
            <Icon name="check" />
          </span>
          {notice}
        </div>
      )}
    </div>
  )
}

export default App
