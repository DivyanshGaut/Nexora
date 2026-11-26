import { useEffect, useState } from 'react'
import { api } from '@/api/client'
import type { ChatMessage, ChatSession, User } from '@/types'
import { Icon, StatusPill } from './Icon'

export function ChatPage({
  user,
  notify,
}: {
  user: User
  notify: (msg: string) => void
}) {
  const [sessions, setSessions] = useState<ChatSession[]>([])
  const [activeId, setActiveId] = useState<number | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)

  const loadSessions = async () => {
    try {
      const res = await api.chat.sessions()
      setSessions(res.sessions)
      if (res.sessions.length > 0 && !activeId) {
        setActiveId(res.sessions[0].id)
      }
    } catch (err: any) {
      notify(err.message || 'Could not load chat sessions')
    }
  }

  useEffect(() => {
    loadSessions()
  }, [])

  useEffect(() => {
    if (!activeId) return
    api.chat
      .messages(activeId)
      .then((res) => setMessages(res.messages))
      .catch(() => {})
  }, [activeId])

  const createNewChat = async () => {
    try {
      const res = await api.chat.createSession('New career strategy chat')
      setSessions((prev) => [res.session, ...prev])
      setActiveId(res.session.id)
    } catch (err: any) {
      notify(err.message || 'Could not create conversation')
    }
  }

  const send = async (textOverride?: string) => {
    const content = (textOverride ?? input).trim()
    if (!content || sending) return
    let targetSessionId = activeId
    if (!targetSessionId) {
      const created = await api.chat.createSession(content.slice(0, 36))
      setSessions((prev) => [created.session, ...prev])
      targetSessionId = created.session.id
      setActiveId(targetSessionId)
    }

    setSending(true)
    if (!textOverride) setInput('')
    try {
      const res = await api.chat.sendMessage(targetSessionId, content)
      setMessages(res.messages)
      await loadSessions()
    } catch (err: any) {
      notify(err.message || 'Message failed')
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="page chat-page">
      <div className="page-title">
        <div>
          <StatusPill text="Context-Aware NLP Advisor" />
          <h1>AI Career Chatbot</h1>
          <p>
            Grounded in {user.full_name}’s active resume, job matches, and Skill
            Gap Action Plan.
          </p>
        </div>
      </div>

      <div className="chat-shell panel">
        <aside>
          <button type="button" className="new-chat" onClick={createNewChat}>
            <Icon name="plus" size={14} /> New conversation
          </button>
          <span>CONVERSATIONS</span>
          {sessions.map((s) => (
            <button
              key={s.id}
              type="button"
              className={s.id === activeId ? 'active-chat-session' : ''}
              onClick={() => setActiveId(s.id)}
            >
              <Icon name="message" size={14} />
              <span>{s.title}</span>
            </button>
          ))}
        </aside>

        <section>
          <header>
            <div className="bot-avatar">
              <Icon name="sparkles" />
            </div>
            <div>
              <strong>NEXORA Career AI</strong>
              <span>
                <i /> Synced · {user.target_role || 'Career Profile'}
              </span>
            </div>
          </header>

          <div className="messages">
            <div className="chat-intro">
              <div className="bot-avatar large">
                <Icon name="sparkles" size={25} />
              </div>
              <h2>Let’s shape your next move, {user.full_name.split(' ')[0]}.</h2>
              <p>
                Ask about your resume ATS score, top semantic job matches, skill
                gaps, paid course recommendations, or interview preparation.
              </p>
            </div>
            {messages.map((m) => (
              <div className={m.role === 'user' ? 'message user' : 'message bot'} key={m.id}>
                {m.role === 'assistant' && (
                  <div className="bot-avatar">
                    <Icon name="sparkles" size={14} />
                  </div>
                )}
                <p>{m.content}</p>
              </div>
            ))}
          </div>

          <div className="prompt-chips">
            {[
              'What skills should I learn next?',
              'Review my resume ATS score',
              'What is my top job match?',
              'Help me prepare for interviews',
            ].map((x) => (
              <button type="button" onClick={() => send(x)} key={x}>
                {x}
              </button>
            ))}
          </div>

          <div className="chat-input">
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault()
                  send()
                }
              }}
              placeholder="Ask NEXORA anything about your career..."
            />
            <button type="button" onClick={() => send()} disabled={sending}>
              <Icon name="arrow" />
            </button>
          </div>
        </section>
      </div>
    </div>
  )
}
