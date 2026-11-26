import type {
  ActionPlanItem,
  ApplicationItem,
  CareerPathPrediction,
  ChatMessage,
  ChatSession,
  Course,
  DashboardData,
  EnhancedBullet,
  InterviewPack,
  Job,
  NotificationItem,
  Resume,
  ResumeAnalysis,
  ResumeComparison,
  ResumeNlpSummary,
  ResumeTemplate,
  ResumeVersion,
  SkillGapResult,
  TrendingSkill,
  User,
} from '@/types'

const TOKEN_KEY = 'nexora_auth_token'
const API_BASE = (import.meta.env.VITE_API_URL as string | undefined) || '/api'

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY)
}

export function setStoredToken(token: string, remember = true): void {
  clearStoredToken()
  if (remember) {
    localStorage.setItem(TOKEN_KEY, token)
  } else {
    sessionStorage.setItem(TOKEN_KEY, token)
  }
}

export function clearStoredToken(): void {
  localStorage.removeItem(TOKEN_KEY)
  sessionStorage.removeItem(TOKEN_KEY)
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken()
  const headers = new Headers(options.headers || {})
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }
  if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  })

  if (!response.ok) {
    let errorMsg = `Request failed (${response.status})`
    try {
      const payload = await response.json()
      errorMsg = payload.error || payload.message || errorMsg
    } catch {
      // ignore json parse failure
    }
    throw new Error(errorMsg)
  }

  return response.json() as Promise<T>
}

export async function downloadWithAuth(path: string, filename: string): Promise<void> {
  const token = getStoredToken()
  const headers = new Headers()
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }
  const response = await fetch(`${API_BASE}${path}`, { headers })
  if (!response.ok) {
    throw new Error('Download failed')
  }
  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}

export const api = {
  health: () => request<{ status: string; google_oauth_client_configured: boolean }>('/health'),

  auth: {
    register: (payload: {
      full_name: string
      email: string
      password: string
      current_role?: string
      target_role?: string
      remember?: boolean
    }) => request<{ token: string; user: User }>('/auth/register', { method: 'POST', body: JSON.stringify(payload) }),

    login: (payload: { email: string; password: string; remember?: boolean }) =>
      request<{ token: string; user: User }>('/auth/login', { method: 'POST', body: JSON.stringify(payload) }),

    google: (payload: {
      id_token?: string
      google_profile?: { name: string; email: string; sub?: string; picture?: string }
      remember?: boolean
    }) => request<{ token: string; user: User }>('/auth/google', { method: 'POST', body: JSON.stringify(payload) }),

    demo: () => request<{ token: string; user: User }>('/auth/demo', { method: 'POST' }),

    me: () => request<{ user: User }>('/auth/me'),

    logout: () => request<{ ok: boolean }>('/auth/logout', { method: 'POST' }),

    passwordStrength: (password: string, email = '') =>
      request<{
        valid: boolean
        errors: string[]
        checks: Record<string, boolean>
        score: number
        label: string
      }>('/auth/password-strength', { method: 'POST', body: JSON.stringify({ password, email }) }),

    forgotPassword: (email: string) =>
      request<{ message: string; dev_reset_code?: string }>('/auth/forgot-password', {
        method: 'POST',
        body: JSON.stringify({ email }),
      }),

    resetPassword: (payload: { email: string; code: string; new_password: string }) =>
      request<{ message: string }>('/auth/reset-password', { method: 'POST', body: JSON.stringify(payload) }),

    changePassword: (payload: { current_password: string; new_password: string }) =>
      request<{ message: string }>('/auth/change-password', { method: 'POST', body: JSON.stringify(payload) }),

    updateProfile: (payload: Partial<User>) =>
      request<{ user: User }>('/auth/profile', { method: 'PATCH', body: JSON.stringify(payload) }),
  },

  dashboard: () => request<DashboardData>('/dashboard'),

  resumes: {
    list: () => request<{ resumes: Resume[] }>('/resumes'),
    create: (payload: Partial<Resume>) =>
      request<{ resume: Resume }>('/resumes', { method: 'POST', body: JSON.stringify(payload) }),
    update: (id: number, payload: Partial<Resume> & { change_note?: string }) =>
      request<{ resume: Resume }>(`/resumes/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
    delete: (id: number) => request<{ ok: boolean }>(`/resumes/${id}`, { method: 'DELETE' }),
    versions: (id: number) => request<{ versions: ResumeVersion[] }>(`/resumes/${id}/versions`),
    restoreVersion: (id: number, versionNumber: number) =>
      request<{ resume: Resume }>(`/resumes/${id}/restore/${versionNumber}`, { method: 'POST' }),
    upload: (file: File, targetRole = '') => {
      const form = new FormData()
      form.append('file', file)
      if (targetRole) form.append('target_role', targetRole)
      return request<{
        resume: Resume
        analysis: ResumeAnalysis
        nlp_summary: ResumeNlpSummary
        extracted_text: string
      }>('/resumes/upload', { method: 'POST', body: form })
    },
    analyze: (payload: { resume_id?: number; text?: string; target_role?: string; job_description?: string }) =>
      request<{ analysis: ResumeAnalysis; resume_title: string }>('/resumes/analyze', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    summarize: (payload: { resume_id?: number; text?: string }) =>
      request<{ nlp_summary: ResumeNlpSummary; resume_title: string }>('/resumes/summarize', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    compare: (payload: {
      resume_a_id?: number
      resume_b_id?: number
      text_a?: string
      text_b?: string
      target_role?: string
    }) => request<{ comparison: ResumeComparison }>('/resumes/compare', { method: 'POST', body: JSON.stringify(payload) }),
    enhance: (payload: { resume_id?: number; bullets?: string[]; target_role?: string }) =>
      request<{ enhanced_bullets: EnhancedBullet[]; recommended_summary: string }>('/resumes/enhance', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
  },

  samples: {
    list: () => request<{ samples: Resume[] }>('/samples'),
    clone: (id: number, useMyProfile = false) =>
      request<{ resume: Resume }>(`/samples/${id}/clone`, {
        method: 'POST',
        body: JSON.stringify({ use_my_profile: useMyProfile, make_primary: true }),
      }),
  },

  templates: {
    list: () => request<{ templates: ResumeTemplate[] }>('/templates'),
    apply: (templateId: string, resumeId?: number) =>
      request<{ message: string; resume: Resume }>(`/templates/${templateId}/apply`, {
        method: 'POST',
        body: JSON.stringify({ resume_id: resumeId }),
      }),
  },

  jobs: {
    list: (params: Record<string, string | number | boolean> = {}) => {
      const sp = new URLSearchParams()
      Object.entries(params).forEach(([k, v]) => {
        if (v !== '' && v !== undefined && v !== null) sp.set(k, String(v))
      })
      const qs = sp.toString()
      return request<{ jobs: Job[]; total: number }>(`/jobs${qs ? `?${qs}` : ''}`)
    },
    toggleSave: (id: number) => request<{ job_id: number; saved: boolean }>(`/jobs/${id}/save`, { method: 'POST' }),
    analyzeJd: (jobDescription: string) =>
      request<{ analysis: any }>('/jobs/analyze-jd', {
        method: 'POST',
        body: JSON.stringify({ job_description: jobDescription }),
      }),
    classifyJd: (jobDescription: string) =>
      request<{ classification: any }>('/jobs/classify-jd', {
        method: 'POST',
        body: JSON.stringify({ job_description: jobDescription }),
      }),
    similarity: (payload: { job_description: string; resume_id?: number; resume_text?: string }) =>
      request<{ similarity: any }>('/jobs/similarity', { method: 'POST', body: JSON.stringify(payload) }),
  },

  career: {
    skillGaps: (targetRole = '', resumeId?: number) => {
      const sp = new URLSearchParams()
      if (targetRole) sp.set('target_role', targetRole)
      if (resumeId) sp.set('resume_id', String(resumeId))
      return request<{ skill_gaps: SkillGapResult; resume_id: number; resume_title: string }>(
        `/career/skill-gaps?${sp.toString()}`,
      )
    },
    trends: (roleFamily = 'All') =>
      request<{ trends: TrendingSkill[]; courses: Course[] }>(
        `/career/trends?role_family=${encodeURIComponent(roleFamily)}`,
      ),
    path: (targetRole = '') =>
      request<{ career_path: CareerPathPrediction }>(
        `/career/path${targetRole ? `?target_role=${encodeURIComponent(targetRole)}` : ''}`,
      ),
    interviewQuestions: (targetRole = '', company = '') =>
      request<{ interview_pack: InterviewPack }>('/career/interview-questions', {
        method: 'POST',
        body: JSON.stringify({ target_role: targetRole, company }),
      }),
    courses: () => request<{ courses: Course[] }>('/courses'),
  },

  actionPlan: {
    list: () => request<{ items: ActionPlanItem[] }>('/action-plan'),
    create: (payload: {
      title: string
      description?: string
      skill_tag?: string
      priority?: 'High' | 'Medium' | 'Low'
      estimated_time?: string
      course_id?: number | null
    }) => request<{ item: ActionPlanItem }>('/action-plan', { method: 'POST', body: JSON.stringify(payload) }),
    update: (id: number, payload: Partial<ActionPlanItem>) =>
      request<{ item: ActionPlanItem }>(`/action-plan/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
    delete: (id: number) => request<{ ok: boolean }>(`/action-plan/${id}`, { method: 'DELETE' }),
  },

  notifications: {
    list: () => request<{ notifications: NotificationItem[]; unread_count: number }>('/notifications'),
    markRead: (id: number) => request<{ ok: boolean }>(`/notifications/${id}/read`, { method: 'PATCH' }),
    markAllRead: () => request<{ ok: boolean }>('/notifications/read-all', { method: 'POST' }),
    generateCourseAlerts: () =>
      request<{ added: number }>('/notifications/generate-course-alerts', { method: 'POST' }),
  },

  applications: {
    list: () => request<{ applications: ApplicationItem[] }>('/applications'),
    create: (payload: Partial<ApplicationItem>) =>
      request<{ application: ApplicationItem }>('/applications', { method: 'POST', body: JSON.stringify(payload) }),
    update: (id: number, payload: Partial<ApplicationItem>) =>
      request<{ application: ApplicationItem }>(`/applications/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
    delete: (id: number) => request<{ ok: boolean }>(`/applications/${id}`, { method: 'DELETE' }),
  },

  chat: {
    sessions: () => request<{ sessions: ChatSession[] }>('/chat/sessions'),
    createSession: (title = 'New career conversation') =>
      request<{ session: ChatSession }>('/chat/sessions', { method: 'POST', body: JSON.stringify({ title }) }),
    messages: (sessionId: number) => request<{ messages: ChatMessage[] }>(`/chat/sessions/${sessionId}/messages`),
    sendMessage: (sessionId: number, message: string) =>
      request<{ messages: ChatMessage[]; intent: string }>(`/chat/sessions/${sessionId}/messages`, {
        method: 'POST',
        body: JSON.stringify({ message }),
      }),
  },

  search: (q: string) =>
    request<{ results: { type: string; title: string; subtitle: string; page: string }[] }>(
      `/search?q=${encodeURIComponent(q)}`,
    ),
}
