export interface UserPreferences {
  weekly_digest: boolean
  job_alerts: boolean
  course_notifications: boolean
}

export interface User {
  id: number
  full_name: string
  email: string
  auth_provider: 'local' | 'google'
  avatar_url?: string | null
  current_role: string
  target_role: string
  location: string
  experience_years: number
  plan: string
  bio: string
  preferences: UserPreferences
  created_at?: string
  last_login_at?: string
}

export interface ResumeExperience {
  role: string
  company: string
  dates: string
  highlights: string[]
}

export interface ResumeEducation {
  degree: string
  school: string
  year: string
}

export interface ResumeProject {
  name: string
  description: string
}

export interface ResumeAnalysis {
  overall_score: number
  ats_score: number
  impact_score: number
  verb_strength_score: number
  keyword_score: number
  completeness_score: number
  readability_score: number
  readability: {
    word_count: number
    sentence_count: number
    flesch_reading_ease: number
    flesch_kincaid_grade: number
    readability_grade: string
    lexical_diversity: number
  }
  role_family: string
  target_role: string
  experience_years: number
  extracted_skills: string[]
  skills_by_category: { name: string; category: string }[]
  domain_distribution: Record<string, number>
  matched_keywords: string[]
  missing_keywords: string[]
  section_checks: { section: string; passed: boolean; detail: string }[]
  strengths: string[]
  issues: { severity: string; title: string; detail: string }[]
  weak_bullets: { original: string; issue: string; suggestion: string }[]
  quantified_bullets: number
  total_bullets: number
  improvements_count: number
  impact_upside_pct: number
  top_tokens: string[]
}

export interface ResumeNlpSummary {
  executive_summary: string
  candidate_name: string
  target_role: string
  role_family: string
  seniority: string
  experience_years: number
  skills_found_count: number
  outcomes_count: number
  top_skills: string[]
  grouped_skills: Record<string, string[]>
  career_themes: string[]
  key_highlights: { sentence: string; importance_score: number }[]
  quantified_outcomes: string[]
  algorithm: string
}

export interface Resume {
  id: number
  user_id: number | null
  is_sample: boolean
  sample_slug?: string | null
  sample_category?: string | null
  title: string
  template_id: string
  full_name: string
  email: string
  phone: string
  location: string
  target_role: string
  summary: string
  experience: ResumeExperience[]
  education: ResumeEducation[]
  skills: string[]
  projects: (ResumeProject | string)[]
  certifications: string[]
  raw_text: string
  source_type: string
  file_name?: string | null
  ats_score: number
  analysis?: ResumeAnalysis
  nlp_summary?: ResumeNlpSummary
  is_primary: boolean
  version: number
  created_at: string
  updated_at: string
}

export interface ResumeVersion {
  id: number
  version_number: number
  ats_score: number
  change_note: string
  created_at: string
  snapshot: Partial<Resume>
}

export interface ResumeTemplate {
  id: string
  name: string
  family: string
  description: string
  accent_color: string
  ats_compatibility: number
  layout_config: {
    headerStyle: string
    font: string
    density: string
    border: string
  }
  highlights: string[]
}

export interface ResumeComparison {
  resume_a: {
    title: string
    ats_score: number
    impact_score: number
    keyword_score: number
    readability_grade: string
    word_count: number
    quantified_bullets: number
    skills_count: number
  }
  resume_b: {
    title: string
    ats_score: number
    impact_score: number
    keyword_score: number
    readability_grade: string
    word_count: number
    quantified_bullets: number
    skills_count: number
  }
  deltas: {
    ats_delta: number
    impact_delta: number
    skills_delta: number
    cosine_similarity_pct: number
  }
  shared_skills: string[]
  unique_to_a: string[]
  unique_to_b: string[]
  winner: 'A' | 'B' | 'Tie'
}

export interface EnhancedBullet {
  original: string
  enhanced: string
  had_metric: boolean
  had_strong_verb: boolean
  changes: string[]
}

export interface Job {
  id: number
  company: string
  logo: string
  role: string
  role_family: string
  seniority: string
  work_mode: string
  location: string
  salary_min: number
  salary_max: number
  salary: string
  source: string
  source_url: string
  posted_at: string
  description: string
  required_skills: string[]
  nice_to_have: string[]
  outcomes: string[]
  verified: boolean
  saved: boolean
  match: number
  skills: string[]
  matched_skills: string[]
  missing: string[]
  missing_skills: string[]
  reasons: { title: string; detail: string }[]
  tfidf_similarity_pct?: number
}

export interface Course {
  id: number
  slug: string
  title: string
  provider: string
  instructor: string
  category: string
  skill_tags: string[]
  level: string
  duration: string
  price_usd: number
  sale_price_usd: number
  rating: number
  students_count: string
  url: string
  description: string
}

export interface NotificationItem {
  id: number
  category: string
  title: string
  message: string
  skill_tag: string
  cta_label: string
  cta_url: string
  is_read: boolean
  created_at: string
  course?: Course | null
}

export interface ActionPlanItem {
  id: number
  title: string
  description: string
  skill_tag: string
  priority: 'High' | 'Medium' | 'Low'
  source_section: string
  estimated_time: string
  status: 'pending' | 'in_progress' | 'completed'
  course_id?: number | null
  course?: {
    id: number
    title: string
    provider: string
    price_usd: number
    sale_price_usd: number
    url: string
  } | null
  created_at: string
  completed_at?: string | null
}

export interface SkillGapResult {
  target_role: string
  role_family: string
  readiness_pct: number
  priority_gaps_count: number
  total_gaps_count: number
  estimated_weeks: number
  matched_skills: { skill: string; present: boolean; proficiency: number; market_demand: number }[]
  missing_gaps: {
    skill: string
    priority: 'High' | 'Medium' | 'Low'
    market_demand_pct: number
    estimated_time: string
    impact_note: string
    recommended_course?: Course | null
  }[]
  skill_breakdown: { skill: string; present: boolean; proficiency: number; market_demand: number }[]
}

export interface ApplicationItem {
  id: number
  job_id?: number | null
  company: string
  role: string
  status: 'Wishlist' | 'Applied' | 'Screening' | 'Interview' | 'Offer' | 'Rejected'
  match_score: number
  notes: string
  next_step: string
  applied_at: string
  updated_at: string
}

export interface DashboardData {
  user: User
  primary_resume_id: number | null
  primary_resume_title: string | null
  metrics: {
    career_ready: number
    ats_score: number
    jobs_discovered: number
    recommended_jobs: number
    avg_skills_match: number
    total_applications: number
    unread_notifications: number
  }
  pipeline: { name: string; count: number; color: string }[]
  activity: {
    '6m': { labels: string[]; values: number[]; total: number }
    year: { labels: string[]; values: number[]; total: number }
  }
  skills_in_demand: { name: string; value: number; present: boolean }[]
  top_matches: Job[]
  career_path: CareerPathPrediction
}

export interface CareerPathPrediction {
  role_family: string
  current_tier: string
  next_tier: string
  aspirational_tier?: string
  ladder: string[]
  current_index?: number
  readiness_pct: number
  estimated_months: number
  milestones?: { step: string; title: string; status: string; detail: string }[]
}

export interface TrendingSkill {
  id: number
  skill_name: string
  role_family: string
  growth_pct: number
  demand_score: number
  avg_salary_lift: string
  summary: string
}

export interface InterviewPack {
  target_role: string
  role_family: string
  company: string
  questions_count: number
  rounds_count: number
  relevance_pct: number
  questions: {
    id: string
    round: string
    difficulty: string
    question: string
    coaching_tip: string
    focus_skill: string
  }[]
}

export interface ChatSession {
  id: number
  user_id: number
  title: string
  created_at: string
  updated_at: string
}

export interface ChatMessage {
  id: number
  session_id: number
  role: 'user' | 'assistant'
  content: string
  created_at: string
}
