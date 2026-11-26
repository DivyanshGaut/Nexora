import { useState } from 'react'
import { api } from '@/api/client'
import type { Course, NotificationItem } from '@/types'
import { Icon } from './Icon'

export function NotificationCenter({
  open,
  onClose,
  notifications,
  unreadCount,
  onRefresh,
  notify,
  navigate,
}: {
  open: boolean
  onClose: () => void
  notifications: NotificationItem[]
  unreadCount: number
  onRefresh: () => Promise<void>
  notify: (msg: string) => void
  navigate: (page: string) => void
}) {
  const [selectedCourse, setSelectedCourse] = useState<Course | null>(null)
  const [busy, setBusy] = useState(false)

  if (!open) return null

  const handleMarkRead = async (id: number) => {
    try {
      await api.notifications.markRead(id)
      await onRefresh()
    } catch {
      notify('Could not mark notification as read')
    }
  }

  const handleMarkAllRead = async () => {
    setBusy(true)
    try {
      await api.notifications.markAllRead()
      await onRefresh()
      notify('All notifications marked as read')
    } finally {
      setBusy(false)
    }
  }

  const handleGenerateCourseAlerts = async () => {
    setBusy(true)
    try {
      const res = await api.notifications.generateCourseAlerts()
      await onRefresh()
      notify(
        res.added > 0
          ? `Added ${res.added} new paid course alert(s) matched to your skill gaps`
          : 'You already have alerts for all top detected skill gaps',
      )
    } catch (err: any) {
      notify(err.message || 'Unable to generate alerts')
    } finally {
      setBusy(false)
    }
  }

  const handleAddCourseToActionPlan = async (notif: NotificationItem) => {
    const course = notif.course
    try {
      await api.actionPlan.create({
        title: course ? `Complete '${course.title}'` : `Upskill in ${notif.skill_tag}`,
        description: notif.message,
        skill_tag: notif.skill_tag || 'Career Growth',
        priority: 'High',
        estimated_time: course?.duration || '3 weeks',
        course_id: course?.id || null,
      })
      if (!notif.is_read) {
        await api.notifications.markRead(notif.id)
      }
      await onRefresh()
      notify('Course added to your Skill Gap Analysis Action Plan')
    } catch (err: any) {
      notify(err.message || 'Already in your Action Plan')
    }
  }

  return (
    <>
      <div className="notif-backdrop" onClick={onClose} />
      <aside className="notif-drawer panel" role="dialog" aria-label="Notifications">
        <div className="notif-head">
          <div>
            <h3>Notifications</h3>
            <span>
              {unreadCount > 0 ? `${unreadCount} unread system alert(s)` : 'All caught up'}
            </span>
          </div>
          <div className="notif-head-actions">
            <button
              className="secondary small-btn"
              onClick={handleGenerateCourseAlerts}
              disabled={busy}
              title="Scan resume gaps for new paid course alerts"
            >
              <Icon name="refresh" size={13} /> Refresh alerts
            </button>
            {unreadCount > 0 && (
              <button className="text-link" onClick={handleMarkAllRead} disabled={busy}>
                Mark all read
              </button>
            )}
            <button className="icon-plain" onClick={onClose} aria-label="Close notifications">
              <Icon name="close" size={16} />
            </button>
          </div>
        </div>

        <div className="notif-list">
          {notifications.length === 0 ? (
            <div className="notif-empty">
              <Icon name="bell" size={26} />
              <strong>No notifications yet</strong>
              <p>Click “Refresh alerts” to get personalized paid-course skill recommendations.</p>
            </div>
          ) : (
            notifications.map((n) => (
              <article
                key={n.id}
                className={`notif-card ${n.is_read ? 'read' : 'unread'}`}
              >
                <div className="notif-card-top">
                  <span className="notif-badge">
                    <Icon name="sparkles" size={11} /> NEXORA SKILL ADVISOR
                  </span>
                  {n.skill_tag && <span className="notif-skill">{n.skill_tag}</span>}
                  {!n.is_read && <i className="unread-dot" title="Unread" />}
                </div>

                <h4>{n.title}</h4>
                <p>{n.message}</p>

                {n.course && (
                  <div className="notif-course-box">
                    <div className="notif-course-meta">
                      <strong>{n.course.title}</strong>
                      <span>
                        {n.course.provider} · {n.course.duration} · {n.course.rating}★ ({n.course.students_count})
                      </span>
                    </div>
                    <div className="notif-course-price">
                      <b>${n.course.sale_price_usd.toFixed(0)}</b>
                      <s>${n.course.price_usd.toFixed(0)}</s>
                    </div>
                  </div>
                )}

                <div className="notif-actions">
                  {n.course && (
                    <button
                      className="primary small-btn"
                      onClick={() => setSelectedCourse(n.course!)}
                    >
                      <Icon name="book" size={13} /> View paid course
                    </button>
                  )}
                  <button
                    className="secondary small-btn"
                    onClick={() => handleAddCourseToActionPlan(n)}
                  >
                    <Icon name="plus" size={13} /> Save to Skill Gap Plan
                  </button>
                  {!n.is_read && (
                    <button
                      className="text-link"
                      onClick={() => handleMarkRead(n.id)}
                    >
                      Mark read
                    </button>
                  )}
                </div>
              </article>
            ))
          )}
        </div>

        <div className="notif-foot">
          <button
            className="panel-link"
            onClick={() => {
              onClose()
              navigate('Skill Gap Analysis')
            }}
          >
            Manage courses &amp; Action Plan in Skill Gap Analysis <Icon name="arrow" size={14} />
          </button>
        </div>
      </aside>

      {selectedCourse && (
        <div className="auth-modal-backdrop" onMouseDown={() => setSelectedCourse(null)}>
          <section
            className="auth-modal course-modal"
            onMouseDown={(e) => e.stopPropagation()}
            role="dialog"
            aria-modal="true"
          >
            <button
              className="auth-close"
              onClick={() => setSelectedCourse(null)}
              aria-label="Close course"
            >
              <Icon name="close" />
            </button>
            <span className="login-eyebrow">NEXORA RECOMMENDED PAID COURSE</span>
            <h2>{selectedCourse.title}</h2>
            <p className="course-sub">
              {selectedCourse.provider} · Instructor: {selectedCourse.instructor} · {selectedCourse.level}
            </p>
            <div className="course-stats-row">
              <span>{selectedCourse.rating} ★ Rating</span>
              <span>{selectedCourse.students_count} Learners</span>
              <span>{selectedCourse.duration}</span>
            </div>
            <p className="course-desc">{selectedCourse.description}</p>
            <div className="skill-tags" style={{ marginBottom: 16 }}>
              {selectedCourse.skill_tags.map((t) => (
                <span key={t}>
                  <Icon name="check" size={12} /> {t}
                </span>
              ))}
            </div>
            <div className="course-price-banner">
              <div>
                <span>NEXORA Member Discount Price</span>
                <strong>
                  ${selectedCourse.sale_price_usd.toFixed(0)}{' '}
                  <s>${selectedCourse.price_usd.toFixed(0)}</s>
                </strong>
              </div>
              <a
                href={selectedCourse.url}
                target="_blank"
                rel="noreferrer"
                className="primary"
                style={{ textDecoration: 'none' }}
                onClick={() => notify(`Opening ${selectedCourse.provider} course page`)}
              >
                Enroll on {selectedCourse.provider.split(' ')[0]} <Icon name="external" size={14} />
              </a>
            </div>
          </section>
        </div>
      )}
    </>
  )
}
