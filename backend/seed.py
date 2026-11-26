import json
from datetime import datetime, timedelta, timezone
from typing import Any

from config import SAMPLE_DIR
from db import db_session, parse_json_col, utc_now_iso
from nlp.analyzer import analyze_resume
from nlp.parser import resume_to_plain_text
from nlp.summarizer import summarize_resume
from utils.auth_utils import hash_password
from utils.pdf_export import build_resume_pdf


def _days_ago(days: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


TEMPLATES = [
    {
        "id": "modern-slate",
        "name": "Modern Slate ATS",
        "family": "Modern",
        "description": "Balanced single-column hierarchy built for 99% ATS parsing accuracy and crisp executive readability.",
        "accent_color": "#27374D",
        "ats_compatibility": 99,
        "layout_config": {"headerStyle": "split", "font": "Inter", "density": "balanced", "border": "#526D82"},
        "highlights": ["Single-column ATS safe", "Clean metric scannability", "Subtle slate accents"],
    },
    {
        "id": "executive-minimal",
        "name": "Executive Minimal",
        "family": "Executive",
        "description": "Refined leadership layout emphasizing strategic outcomes, scope, and board-ready clarity.",
        "accent_color": "#1E293B",
        "ats_compatibility": 98,
        "layout_config": {"headerStyle": "centered", "font": "Georgia", "density": "airy", "border": "#1E293B"},
        "highlights": ["Leadership narrative focus", "Generous whitespace", "Classic typographic contrast"],
    },
    {
        "id": "tech-precision",
        "name": "Tech Precision",
        "family": "Technical",
        "description": "Engineered for software, AI/ML, and data specialists with prominent skills taxonomy & stack grouping.",
        "accent_color": "#0F4C5C",
        "ats_compatibility": 99,
        "layout_config": {"headerStyle": "left-bar", "font": "Inter", "density": "compact", "border": "#0F4C5C"},
        "highlights": ["Top-loaded tech stack", "High bullet density", "GitHub & system metric cues"],
    },
    {
        "id": "product-strategist",
        "name": "Product Strategist",
        "family": "Modern",
        "description": "Designed for Product Designers and PMs to spotlight user metrics, launches, and cross-functional impact.",
        "accent_color": "#4338CA",
        "ats_compatibility": 97,
        "layout_config": {"headerStyle": "accent-band", "font": "Inter", "density": "balanced", "border": "#4338CA"},
        "highlights": ["Outcome-first framing", "Clear role progression", "Portfolio link header"],
    },
    {
        "id": "compact-academic",
        "name": "Compact Academic",
        "family": "Minimal",
        "description": "Dense single-page structure ideal for research, publications, certifications, and fellowships.",
        "accent_color": "#374151",
        "ats_compatibility": 98,
        "layout_config": {"headerStyle": "classic", "font": "Serif", "density": "compact", "border": "#374151"},
        "highlights": ["Research & publication ready", "Strict monochrome ATS", "Max information per page"],
    },
    {
        "id": "clean-nordic",
        "name": "Clean Nordic",
        "family": "Minimal",
        "description": "Calm, structured grid typography with soft divider rules and crisp section rhythm.",
        "accent_color": "#3B596A",
        "ats_compatibility": 98,
        "layout_config": {"headerStyle": "minimal", "font": "Inter", "density": "airy", "border": "#9DB2BF"},
        "highlights": ["Ultra-clean visual rhythm", "Zero parsing clutter", "Recruiter 6-second scan"],
    },
]


SAMPLE_RESUMES_DATA = [
    {
        "sample_slug": "sample-senior-product-designer",
        "sample_category": "Product Design",
        "title": "Sample — Senior Product Designer (Alex Morgan)",
        "template_id": "modern-slate",
        "full_name": "Alex Morgan",
        "email": "alex.morgan@nexora.ai",
        "phone": "+1 (415) 555-0184",
        "location": "New York, NY",
        "target_role": "Senior Product Designer",
        "summary": "Strategic Senior Product Designer with 7+ years of experience crafting B2B SaaS platforms, scalable design systems, and research-driven AI workflows that boost user activation and retention.",
        "experience": [
            {
                "role": "Senior Product Designer",
                "company": "Arc Systems",
                "dates": "2021 — Present",
                "highlights": [
                    "Led end-to-end product design across three core SaaS workflows, increasing new-user activation by 24% across 140,000+ monthly active users.",
                    "Architected and governed a multi-brand Figma Design System with 120+ accessible WCAG AA components, cutting UI engineering handoff time by 35%.",
                    "Partnered with PM and ML teams to prototype AI-assisted onboarding flows through 40+ moderated UX research sessions.",
                ],
            },
            {
                "role": "Product Designer",
                "company": "Northstar Labs",
                "dates": "2018 — 2021",
                "highlights": [
                    "Redesigned enterprise analytics dashboards used by 80,000+ customers, reducing support tickets by 31%.",
                    "Established weekly usability testing and A/B experimentation cadence with data analysts, improving feature adoption by 19%.",
                ],
            },
        ],
        "education": [
            {"degree": "BFA, Graphic & Interaction Design", "school": "Rhode Island School of Design", "year": "2017"}
        ],
        "skills": [
            "Product Design", "Figma", "Design Systems", "UX Research",
            "Prototyping", "Accessibility", "Data Analysis", "Cross-Functional Leadership", "HTML/CSS"
        ],
        "projects": [
            {"name": "Arc Design Token Pipeline", "description": "Automated Figma-to-React token synchronization reducing visual regressions by 42%."}
        ],
        "certifications": ["Nielsen Norman Group UX Certification"],
    },
    {
        "sample_slug": "sample-fullstack-engineer",
        "sample_category": "Software Engineering",
        "title": "Sample — Senior Full-Stack Engineer (Aarav Mehta)",
        "template_id": "tech-precision",
        "full_name": "Aarav Mehta",
        "email": "aarav.mehta@nexora.ai",
        "phone": "+1 (206) 555-0142",
        "location": "Seattle, WA",
        "target_role": "Senior Full-Stack Software Engineer",
        "summary": "Senior Full-Stack Software Engineer with 6+ years of experience architecting high-throughput TypeScript, React, Python, and PostgreSQL web platforms serving millions of daily API requests.",
        "experience": [
            {
                "role": "Senior Software Engineer",
                "company": "CloudPulse Technologies",
                "dates": "2022 — Present",
                "highlights": [
                    "Engineered distributed billing and telemetry microservices in Python and Node.js handling 18,000 requests/sec at 99.98% uptime.",
                    "Migrated legacy dashboard to React, TypeScript, and Next.js with edge caching, reducing p95 page load latency by 48%.",
                    "Automated CI/CD pipelines with Docker, Kubernetes, and GitHub Actions, shrinking deployment cycle time from 45 minutes to 6 minutes.",
                ],
            },
            {
                "role": "Software Engineer",
                "company": "FinEdge Systems",
                "dates": "2019 — 2022",
                "highlights": [
                    "Built REST APIs and PostgreSQL query optimizations that cut financial reconciliation batch times by 62%.",
                    "Mentored 5 junior engineers through code reviews and comprehensive Jest/Pytest integration suites achieving 91% coverage.",
                ],
            },
        ],
        "education": [
            {"degree": "B.Tech, Computer Science & Engineering", "school": "IIIT Hyderabad", "year": "2019"}
        ],
        "skills": [
            "TypeScript", "React", "Next.js", "Python", "Node.js", "PostgreSQL",
            "REST APIs", "Docker", "Kubernetes", "AWS", "System Design", "Testing", "CI/CD"
        ],
        "projects": [
            {"name": "PulseStream Real-time Query Engine", "description": "Open-source WebSocket + Redis analytics aggregator with 1.4k GitHub stars."}
        ],
        "certifications": ["AWS Certified Solutions Architect — Associate"],
    },
    {
        "sample_slug": "sample-ml-nlp-engineer",
        "sample_category": "AI / ML & NLP",
        "title": "Sample — Machine Learning & NLP Engineer (Priya Sharma)",
        "template_id": "tech-precision",
        "full_name": "Priya Sharma",
        "email": "priya.sharma@nexora.ai",
        "phone": "+1 (650) 555-0199",
        "location": "San Francisco, CA",
        "target_role": "Senior NLP & Machine Learning Engineer",
        "summary": "Applied Machine Learning & NLP Engineer with 5+ years of production experience building transformer models, RAG pipelines, semantic search, and low-latency LLM evaluation systems.",
        "experience": [
            {
                "role": "Machine Learning Engineer II",
                "company": "Vectra AI",
                "dates": "2022 — Present",
                "highlights": [
                    "Architected hybrid BM25 + dense vector RAG retrieval pipeline in Python and PyTorch, improving answer precision by 29% across 4M enterprise documents.",
                    "Fine-tuned compact DeBERTa and RoBERTa classifiers for multi-label document routing, reducing GPU inference costs by $140k annually.",
                    "Deployed FastAPI model-serving endpoints on Docker and AWS ECS with automated MLOps drift monitoring.",
                ],
            },
            {
                "role": "NLP Data Scientist",
                "company": "InsightGrid",
                "dates": "2020 — 2022",
                "highlights": [
                    "Built custom SpaCy named-entity recognition and TextRank summarization pipelines processing 250,000+ customer transcripts weekly.",
                    "Reduced false-positive intent routing errors by 34% via Scikit-learn ensemble calibration.",
                ],
            },
        ],
        "education": [
            {"degree": "M.S., Computer Science (NLP Track)", "school": "Georgia Institute of Technology", "year": "2020"}
        ],
        "skills": [
            "Python", "NLP", "PyTorch", "Transformers", "LLMs", "RAG",
            "Scikit-learn", "SpaCy", "LangChain", "FastAPI", "Docker", "MLOps", "SQL", "AWS"
        ],
        "projects": [
            {"name": "EvalBench-RAG", "description": "Automated groundedness and hallucination benchmark suite for enterprise LLM retrieval."}
        ],
        "certifications": ["DeepLearning.AI Natural Language Processing Specialization"],
    },
    {
        "sample_slug": "sample-data-analyst",
        "sample_category": "Data & Analytics",
        "title": "Sample — Senior Data & Product Analyst (Elena Rostova)",
        "template_id": "executive-minimal",
        "full_name": "Elena Rostova",
        "email": "elena.rostova@nexora.ai",
        "phone": "+1 (312) 555-0171",
        "location": "Chicago, IL",
        "target_role": "Senior Product Data Analyst",
        "summary": "Analytical Senior Product Data Analyst with 5+ years turning behavioral telemetry, SQL warehouses, and A/B experimentation into measurable revenue and retention growth.",
        "experience": [
            {
                "role": "Senior Data Analyst",
                "company": "MetricFlow",
                "dates": "2021 — Present",
                "highlights": [
                    "Owned product funnel analytics and experimentation across 1.2M MAU, identifying onboarding friction whose fix lifted Day-30 retention by 14%.",
                    "Modeled 45+ modular dbt data pipelines in Snowflake and built self-serve Tableau & Looker dashboards saving 18 hours/week for leadership.",
                    "Designed causal inference pricing experiments generating $2.4M in incremental ARR.",
                ],
            },
            {
                "role": "Data Analyst",
                "company": "RetailPulse",
                "dates": "2019 — 2021",
                "highlights": [
                    "Automated Python and Pandas cohort reporting scripts reducing monthly close analysis time by 70%.",
                    "Partnered with marketing to optimize attribution modeling, improving ROAS by 22%.",
                ],
            },
        ],
        "education": [
            {"degree": "B.S., Statistics & Data Science", "school": "University of Illinois Urbana-Champaign", "year": "2019"}
        ],
        "skills": [
            "SQL", "Python", "Pandas", "Data Analysis", "A/B Testing",
            "Snowflake", "dbt", "Tableau", "Looker", "Statistics", "Data Storytelling"
        ],
        "projects": [
            {"name": "Self-Serve Experimentation Calculator", "description": "Internal Bayesian sample-size and power diagnostics portal."}
        ],
        "certifications": ["dbt Analytics Engineering Certification"],
    },
    {
        "sample_slug": "sample-product-manager",
        "sample_category": "Product Management",
        "title": "Sample — Technical Product Manager (Marcus Chen)",
        "template_id": "product-strategist",
        "full_name": "Marcus Chen",
        "email": "marcus.chen@nexora.ai",
        "phone": "+1 (512) 555-0136",
        "location": "Austin, TX",
        "target_role": "Senior Technical Product Manager",
        "summary": "Outcome-driven Technical Product Manager with 6+ years leading AI-enabled developer platforms, cross-functional engineering squads, and B2B monetization initiatives.",
        "experience": [
            {
                "role": "Senior Product Manager",
                "company": "RelayPlatform",
                "dates": "2021 — Present",
                "highlights": [
                    "Launched AI Copilot workflow assistant from 0-to-1, reaching $4.8M ARR and 68% weekly active adoption within 9 months.",
                    "Defined quarterly product strategy, PRDs, and SQL KPI dashboards for 3 engineering squads (22 engineers & designers).",
                    "Spearheaded enterprise SSO and compliance roadmap unlocking 19 Fortune 500 contracts.",
                ],
            },
            {
                "role": "Product Manager",
                "company": "StackPilot",
                "dates": "2019 — 2021",
                "highlights": [
                    "Revamped self-serve developer onboarding using A/B experiments, boosting free-to-paid conversion by 27%.",
                    "Conducted 100+ customer discovery interviews to prioritize API observability features.",
                ],
            },
        ],
        "education": [
            {"degree": "MBA, Technology Management", "school": "University of Texas at Austin", "year": "2019"}
        ],
        "skills": [
            "Product Strategy", "Product Management", "SQL", "Data Analysis",
            "A/B Testing", "Agile", "Go-to-Market", "LLMs", "Cross-Functional Leadership", "UX Research"
        ],
        "projects": [
            {"name": "AI Feature Evaluation Playbook", "description": "Standardized precision/recall and user-trust gates for AI product launches."}
        ],
        "certifications": ["Reforge Product Strategy & Growth Series"],
    },
]


JOBS_SEED = [
    {
        "company": "Linear",
        "logo": "L",
        "role": "Senior Product Designer",
        "role_family": "Product Design",
        "seniority": "Senior",
        "work_mode": "Remote",
        "location": "Remote · US & Europe",
        "salary_min": 165000,
        "salary_max": 205000,
        "salary_display": "$165k–$205k",
        "source": "Company",
        "source_url": "https://linear.app/careers",
        "posted_at": _days_ago(1),
        "description": "Craft fast, purposeful product workflows and evolve our design system. Collaborate with engineering and product leads using Figma, interactive prototyping in Framer, UX research, and data analysis.",
        "required_skills": ["Product Design", "Figma", "Design Systems", "UX Research", "Prototyping"],
        "nice_to_have": ["Framer", "AI Prototyping", "React"],
        "outcomes": ["Elevate core planning speed", "Scale accessible component primitives", "Ship high-craft AI triage workflows"],
    },
    {
        "company": "Notion",
        "logo": "N",
        "role": "Product Designer, AI Workspace",
        "role_family": "Product Design",
        "seniority": "Senior",
        "work_mode": "Hybrid",
        "location": "San Francisco, CA",
        "salary_min": 175000,
        "salary_max": 220000,
        "salary_display": "$175k–$220k",
        "source": "LinkedIn",
        "source_url": "https://www.notion.so/careers",
        "posted_at": _days_ago(2),
        "description": "Shape the future of connected workspaces with generative AI. We need strong AI prototyping, UX research, design systems mastery, and SQL/data fluency to validate product hypotheses.",
        "required_skills": ["Product Design", "AI Prototyping", "Figma", "Design Systems", "UX Research"],
        "nice_to_have": ["SQL", "Data Analysis", "LLMs"],
        "outcomes": ["Increase AI assistant daily retention", "Simplify knowledge retrieval UX"],
    },
    {
        "company": "Vercel",
        "logo": "V",
        "role": "Staff UX Engineer",
        "role_family": "Product Design",
        "seniority": "Staff / Lead",
        "work_mode": "Remote",
        "location": "Remote · Global",
        "salary_min": 185000,
        "salary_max": 235000,
        "salary_display": "$185k–$235k",
        "source": "Company",
        "source_url": "https://vercel.com/careers",
        "posted_at": _days_ago(1),
        "description": "Bridge design systems and production frontend engineering with React, TypeScript, Next.js, Tailwind CSS, Accessibility, and Framer interactive prototyping.",
        "required_skills": ["React", "TypeScript", "Design Systems", "Accessibility", "Next.js"],
        "nice_to_have": ["Framer", "Web Performance", "Figma"],
        "outcomes": ["Build zero-latency design system primitives", "Improve developer dashboard Core Web Vitals"],
    },
    {
        "company": "Figma",
        "logo": "F",
        "role": "Lead Product Designer, Systems",
        "role_family": "Product Design",
        "seniority": "Staff / Lead",
        "work_mode": "Hybrid",
        "location": "New York, NY",
        "salary_min": 195000,
        "salary_max": 245000,
        "salary_display": "$195k–$245k",
        "source": "Company",
        "source_url": "https://www.figma.com/careers",
        "posted_at": _days_ago(3),
        "description": "Lead design systems tooling and AI prototyping experiences. Partner across product strategy, research, and engineering leadership.",
        "required_skills": ["Design Systems", "Figma", "Product Design", "AI Prototyping", "Cross-Functional Leadership"],
        "nice_to_have": ["Systems Thinking", "Data Storytelling"],
        "outcomes": ["Define next-gen design token workflows", "Mentor senior designers"],
    },
    {
        "company": "Stripe",
        "logo": "S",
        "role": "Senior Full-Stack Engineer, Billing",
        "role_family": "Software Engineering",
        "seniority": "Senior",
        "work_mode": "Hybrid",
        "location": "Seattle, WA · Hybrid",
        "salary_min": 185000,
        "salary_max": 240000,
        "salary_display": "$185k–$240k",
        "source": "LinkedIn",
        "source_url": "https://stripe.com/jobs",
        "posted_at": _days_ago(1),
        "description": "Build resilient subscription billing APIs and merchant dashboards using TypeScript, React, Python, PostgreSQL, and distributed microservices at global scale.",
        "required_skills": ["TypeScript", "React", "Python", "PostgreSQL", "System Design", "REST APIs"],
        "nice_to_have": ["AWS", "Docker", "Testing"],
        "outcomes": ["Achieve 99.999% billing pipeline reliability", "Cut merchant integration time by 40%"],
    },
    {
        "company": "Datadog",
        "logo": "D",
        "role": "Senior Frontend & Platform Engineer",
        "role_family": "Software Engineering",
        "seniority": "Senior",
        "work_mode": "Hybrid",
        "location": "New York, NY",
        "salary_min": 170000,
        "salary_max": 215000,
        "salary_display": "$170k–$215k",
        "source": "Indeed",
        "source_url": "https://careers.datadoghq.com",
        "posted_at": _days_ago(4),
        "description": "Architect ultra-fast telemetry visualizations in React and TypeScript backed by Node.js, Go, Redis, and Kubernetes.",
        "required_skills": ["TypeScript", "React", "Web Performance", "Testing", "REST APIs"],
        "nice_to_have": ["Node.js", "Docker", "Kubernetes", "GraphQL"],
        "outcomes": ["Render 1M+ live metric points smoothly", "Improve frontend bundle speed"],
    },
    {
        "company": "Supabase",
        "logo": "SB",
        "role": "Full-Stack Engineer, AI & Studio",
        "role_family": "Software Engineering",
        "seniority": "Senior",
        "work_mode": "Remote",
        "location": "Remote · Global",
        "salary_min": 155000,
        "salary_max": 195000,
        "salary_display": "$155k–$195k",
        "source": "Company",
        "source_url": "https://supabase.com/careers",
        "posted_at": _days_ago(2),
        "description": "Develop SQL Studio, pgvector AI search tooling, and edge dashboards using Next.js, TypeScript, React, PostgreSQL, and Docker.",
        "required_skills": ["TypeScript", "React", "Next.js", "PostgreSQL", "SQL"],
        "nice_to_have": ["RAG", "Docker", "Tailwind CSS"],
        "outcomes": ["Ship AI SQL assistant improvements", "Scale developer Studio experience"],
    },
    {
        "company": "Anthropic",
        "logo": "A",
        "role": "Applied AI / NLP Engineer",
        "role_family": "AI / ML & NLP",
        "seniority": "Senior",
        "work_mode": "Hybrid",
        "location": "San Francisco, CA",
        "salary_min": 210000,
        "salary_max": 285000,
        "salary_display": "$210k–$285k",
        "source": "Company",
        "source_url": "https://www.anthropic.com/careers",
        "posted_at": _days_ago(1),
        "description": "Design robust LLM evaluation harnesses, RAG architectures, prompt engineering tools, and Python/PyTorch inference services.",
        "required_skills": ["Python", "NLP", "LLMs", "RAG", "PyTorch", "Prompt Engineering"],
        "nice_to_have": ["Transformers", "FastAPI", "Docker", "MLOps"],
        "outcomes": ["Reduce hallucination rates across enterprise tasks", "Scale automated eval pipelines"],
    },
    {
        "company": "Hugging Face",
        "logo": "HF",
        "role": "Machine Learning Engineer, NLP Open Source",
        "role_family": "AI / ML & NLP",
        "seniority": "Senior",
        "work_mode": "Remote",
        "location": "Remote · US & Europe",
        "salary_min": 175000,
        "salary_max": 230000,
        "salary_display": "$175k–$230k",
        "source": "Company",
        "source_url": "https://huggingface.co/jobs",
        "posted_at": _days_ago(3),
        "description": "Optimize Transformers, embeddings, and quantized LLM serving pipelines with Python, PyTorch, Docker, and Kubernetes.",
        "required_skills": ["Python", "PyTorch", "Transformers", "NLP", "LLMs"],
        "nice_to_have": ["Docker", "Kubernetes", "MLOps", "FastAPI"],
        "outcomes": ["Accelerate transformer inference throughput by 2x"],
    },
    {
        "company": "Cohere",
        "logo": "C",
        "role": "Senior NLP Retrieval & Search Engineer",
        "role_family": "AI / ML & NLP",
        "seniority": "Senior",
        "work_mode": "Remote",
        "location": "Remote · North America",
        "salary_min": 180000,
        "salary_max": 240000,
        "salary_display": "$180k–$240k",
        "source": "LinkedIn",
        "source_url": "https://cohere.com/careers",
        "posted_at": _days_ago(2),
        "description": "Build multilingual semantic search, rerankers, and RAG pipelines with Python, Scikit-learn, PyTorch, FastAPI, and MLOps.",
        "required_skills": ["Python", "NLP", "RAG", "Machine Learning", "PyTorch"],
        "nice_to_have": ["FastAPI", "MLOps", "LangChain", "AWS"],
        "outcomes": ["Improve enterprise recall@10 by 18%"],
    },
    {
        "company": "Snowflake",
        "logo": "SN",
        "role": "Senior Product Data Analyst",
        "role_family": "Data & Analytics",
        "seniority": "Senior",
        "work_mode": "Hybrid",
        "location": "San Mateo, CA / Chicago, IL",
        "salary_min": 150000,
        "salary_max": 190000,
        "salary_display": "$150k–$190k",
        "source": "LinkedIn",
        "source_url": "https://careers.snowflake.com",
        "posted_at": _days_ago(2),
        "description": "Lead product telemetry modeling using SQL, dbt, Snowflake, Python, A/B Testing, and executive Data Storytelling in Tableau/Looker.",
        "required_skills": ["SQL", "Snowflake", "dbt", "Python", "Data Analysis", "A/B Testing"],
        "nice_to_have": ["Tableau", "Looker", "Data Storytelling", "Statistics"],
        "outcomes": ["Drive self-serve adoption telemetry", "Guide pricing & packaging decisions"],
    },
    {
        "company": "Airbnb",
        "logo": "AB",
        "role": "Staff Analytics Engineer & Data Scientist",
        "role_family": "Data & Analytics",
        "seniority": "Staff / Lead",
        "work_mode": "Remote",
        "location": "Remote · US",
        "salary_min": 185000,
        "salary_max": 235000,
        "salary_display": "$185k–$235k",
        "source": "Company",
        "source_url": "https://careers.airbnb.com",
        "posted_at": _days_ago(4),
        "description": "Build scalable experimentation metrics, causal inference models, Spark/dbt tables, and clear executive narratives.",
        "required_skills": ["SQL", "Python", "Statistics", "A/B Testing", "dbt", "Pandas"],
        "nice_to_have": ["Spark", "Data Storytelling", "Snowflake"],
        "outcomes": ["Standardize marketplace experiment metrics"],
    },
    {
        "company": "OpenAI",
        "logo": "O",
        "role": "Technical Product Manager, Platform APIs",
        "role_family": "Product Management",
        "seniority": "Senior",
        "work_mode": "Hybrid",
        "location": "San Francisco, CA",
        "salary_min": 210000,
        "salary_max": 290000,
        "salary_display": "$210k–$290k",
        "source": "Company",
        "source_url": "https://openai.com/careers",
        "posted_at": _days_ago(1),
        "description": "Own developer API roadmap, LLM evaluation frameworks, SQL usage analytics, and enterprise Go-to-Market execution.",
        "required_skills": ["Product Strategy", "Product Management", "LLMs", "SQL", "Go-to-Market", "Cross-Functional Leadership"],
        "nice_to_have": ["Prompt Engineering", "Python", "A/B Testing"],
        "outcomes": ["Accelerate enterprise developer adoption", "Ship reliable agentic tool APIs"],
    },
    {
        "company": "Atlassian",
        "logo": "AT",
        "role": "Senior Product Manager, AI Workflows",
        "role_family": "Product Management",
        "seniority": "Senior",
        "work_mode": "Remote",
        "location": "Remote · US / Austin, TX",
        "salary_min": 165000,
        "salary_max": 210000,
        "salary_display": "$165k–$210k",
        "source": "Indeed",
        "source_url": "https://www.atlassian.com/company/careers",
        "posted_at": _days_ago(3),
        "description": "Lead AI-assisted sprint planning & discovery using strong Product Strategy, Agile, UX Research, Data Analysis, and A/B Testing.",
        "required_skills": ["Product Strategy", "Product Management", "Agile", "Data Analysis", "UX Research"],
        "nice_to_have": ["LLMs", "SQL", "Go-to-Market"],
        "outcomes": ["Double AI workflow weekly active teams"],
    },
]


COURSES_SEED = [
    {
        "slug": "ai-prototyping-product-builders",
        "title": "Generative AI & Interactive Prototyping for Product Designers",
        "provider": "DeepLearning.AI × Coursera",
        "instructor": "Andrew Ng & Design Lab Faculty",
        "category": "Design & AI",
        "skill_tags": ["AI Prototyping", "LLMs", "Prompt Engineering", "Prototyping"],
        "level": "Intermediate",
        "duration": "4 weeks",
        "price_usd": 79.0,
        "sale_price_usd": 49.0,
        "rating": 4.9,
        "students_count": "42,800+",
        "url": "https://www.coursera.org/learn/generative-ai-for-everyone",
        "description": "Master AI-native interface patterns, live LLM prototype testing, and confidence-calibrating UX for modern product teams.",
    },
    {
        "slug": "framer-motion-design-systems",
        "title": "Interactive Prototyping & Production Motion with Framer",
        "provider": "Design+Code Academy",
        "instructor": "Meng To",
        "category": "Design & Frontend",
        "skill_tags": ["Framer", "Prototyping", "Interaction Design", "Design Systems"],
        "level": "Intermediate",
        "duration": "3 weeks",
        "price_usd": 129.0,
        "sale_price_usd": 69.0,
        "rating": 4.8,
        "students_count": "18,400+",
        "url": "https://www.framer.com/academy/",
        "description": "Build responsive, code-backed interactive prototypes and component systems in Framer ready for stakeholder & user testing.",
    },
    {
        "slug": "sql-product-analytics-mastery",
        "title": "SQL & Experimentation Analytics for Product & Design Leaders",
        "provider": "Reforge",
        "instructor": "Crystal Widjaja",
        "category": "Data & Analytics",
        "skill_tags": ["SQL", "Data Analysis", "A/B Testing", "Data Storytelling"],
        "level": "Intermediate",
        "duration": "4 weeks",
        "price_usd": 199.0,
        "sale_price_usd": 99.0,
        "rating": 4.9,
        "students_count": "29,100+",
        "url": "https://www.reforge.com/",
        "description": "Write analytical SQL queries, design statistically sound A/B tests, and present product impact narratives executives trust.",
    },
    {
        "slug": "nextjs-react-typescript-scale",
        "title": "Full-Stack TypeScript, React 19 & Next.js Architecture",
        "provider": "Frontend Masters",
        "instructor": "Scott Moss & Steve Kinney",
        "category": "Software Engineering",
        "skill_tags": ["Next.js", "React", "TypeScript", "Web Performance", "Testing"],
        "level": "Senior",
        "duration": "5 weeks",
        "price_usd": 149.0,
        "sale_price_usd": 79.0,
        "rating": 4.9,
        "students_count": "51,200+",
        "url": "https://frontendmasters.com/",
        "description": "Architect edge-rendered Next.js applications, resilient TypeScript contracts, and sub-100ms Core Web Vitals.",
    },
    {
        "slug": "rag-llm-production-systems",
        "title": "LLM Engineering, RAG & Evaluation Systems in Production",
        "provider": "DeepLearning.AI",
        "instructor": "Harrison Chase & Jerry Liu",
        "category": "AI & NLP",
        "skill_tags": ["RAG", "LLMs", "NLP", "LangChain", "Prompt Engineering"],
        "level": "Advanced",
        "duration": "4 weeks",
        "price_usd": 149.0,
        "sale_price_usd": 89.0,
        "rating": 4.9,
        "students_count": "64,500+",
        "url": "https://www.deeplearning.ai/",
        "description": "Build hybrid vector + BM25 retrieval pipelines, fine-tune rerankers, and automate groundedness evaluations.",
    },
    {
        "slug": "mlops-kubernetes-deployment",
        "title": "MLOps, Docker & Kubernetes Model Serving at Scale",
        "provider": "Udacity",
        "instructor": "Noah Gift",
        "category": "Cloud & MLOps",
        "skill_tags": ["MLOps", "Kubernetes", "Docker", "AWS", "CI/CD"],
        "level": "Advanced",
        "duration": "6 weeks",
        "price_usd": 249.0,
        "sale_price_usd": 119.0,
        "rating": 4.8,
        "students_count": "22,300+",
        "url": "https://www.udacity.com/",
        "description": "Containerize ML/FastAPI inference services, orchestrate Kubernetes autoscaling, and monitor model drift in production.",
    },
    {
        "slug": "system-design-distributed-scale",
        "title": "Grokking Modern Distributed System Design",
        "provider": "Educative",
        "instructor": "Alex Xu & Systems Team",
        "category": "Software Engineering",
        "skill_tags": ["System Design", "Microservices", "Redis", "PostgreSQL", "AWS"],
        "level": "Senior",
        "duration": "5 weeks",
        "price_usd": 139.0,
        "sale_price_usd": 69.0,
        "rating": 4.9,
        "students_count": "88,000+",
        "url": "https://www.educative.io/",
        "description": "Master consistent hashing, caching tiers, event-driven queues, sharding, and senior system-design interviews.",
    },
    {
        "slug": "dbt-snowflake-analytics-eng",
        "title": "Modern Analytics Engineering with dbt & Snowflake",
        "provider": "CoRise / Uplimit",
        "instructor": "Emily Riederer",
        "category": "Data & Analytics",
        "skill_tags": ["dbt", "Snowflake", "SQL", "Statistics", "Looker"],
        "level": "Intermediate",
        "duration": "4 weeks",
        "price_usd": 179.0,
        "sale_price_usd": 95.0,
        "rating": 4.8,
        "students_count": "15,700+",
        "url": "https://uplimit.com/",
        "description": "Structure tested, modular warehouse models, incremental pipelines, and executive-ready semantic layers.",
    },
    {
        "slug": "executive-product-strategy",
        "title": "AI Product Strategy & Executive Roadmapping",
        "provider": "Maven",
        "instructor": "Shreyas Doshi & Marty Cagan",
        "category": "Product & Leadership",
        "skill_tags": ["Product Strategy", "Go-to-Market", "Cross-Functional Leadership", "Systems Thinking"],
        "level": "Senior",
        "duration": "3 weeks",
        "price_usd": 299.0,
        "sale_price_usd": 149.0,
        "rating": 4.9,
        "students_count": "31,400+",
        "url": "https://maven.com/",
        "description": "Frame high-leverage product bets, sharpen executive storytelling, and ship differentiated AI capabilities.",
    },
    {
        "slug": "accessibility-wcag-systems",
        "title": "Accessible Design Systems & Inclusive Engineering (WCAG 2.2)",
        "provider": "Interaction Design Foundation",
        "instructor": "Vitaly Friedman",
        "category": "Design & UX",
        "skill_tags": ["Accessibility", "Design Systems", "UX Research", "HTML/CSS"],
        "level": "Intermediate",
        "duration": "3 weeks",
        "price_usd": 99.0,
        "sale_price_usd": 45.0,
        "rating": 4.8,
        "students_count": "37,600+",
        "url": "https://www.interaction-design.org/",
        "description": "Embed keyboard navigation, contrast tokens, and assistive-technology audits directly into your design system.",
    },
]


TRENDS_SEED = [
    ("AI Prototyping", "Product Design", 46, 94, "+$22k", "Rapid LLM-assisted interactive prototyping is now requested in 41% of Senior Product Design JDs."),
    ("Design Systems", "Product Design", 31, 91, "+$18k", "Cross-platform Figma token pipelines & WCAG 2.2 accessibility governance remain top differentiators."),
    ("Data Storytelling", "Product Design", 26, 82, "+$15k", "Connecting UX decisions directly to activation, retention, and revenue lifts interview conversion."),
    ("RAG & Vector Search", "AI / ML & NLP", 58, 96, "+$32k", "Hybrid semantic + lexical retrieval with automated evaluation dominates applied enterprise AI hiring."),
    ("LLM Evaluation", "AI / ML & NLP", 52, 92, "+$28k", "Systematic precision, groundedness, and latency evals separate production AI engineers from hobbyists."),
    ("MLOps & Serving", "AI / ML & NLP", 35, 88, "+$24k", "Dockerized FastAPI endpoints, Kubernetes GPU autoscaling, and drift monitoring remain scarce skills."),
    ("TypeScript & Next.js", "Software Engineering", 38, 95, "+$20k", "End-to-end type-safe full-stack React architectures dominate modern product engineering roles."),
    ("System Design", "Software Engineering", 29, 93, "+$30k", "High-availability caching, queueing, and PostgreSQL scaling determine Senior+ hiring bars."),
    ("dbt & Snowflake", "Data & Analytics", 41, 90, "+$19k", "Modular SQL transformations and tested semantic layers are replacing ad-hoc BI reporting."),
    ("AI Product Strategy", "Product Management", 49, 93, "+$26k", "PMs who pair customer discovery with LLM cost/quality trade-offs command top compensation."),
]


def _write_sample_files(sample: dict[str, Any]) -> None:
    slug = sample["sample_slug"]
    txt_content = resume_to_plain_text(sample)
    (SAMPLE_DIR / f"{slug}.txt").write_text(txt_content, encoding="utf-8")
    pdf_bytes = build_resume_pdf(sample)
    (SAMPLE_DIR / f"{slug}.pdf").write_bytes(pdf_bytes)


def provision_user_workspace(
    conn: Any,
    user_id: int,
    full_name: str,
    email: str,
    target_role: str = "Senior Product Designer",
    current_role: str = "Product Designer",
    experience_years: float = 5.0,
    is_demo_alex: bool = False,
) -> None:
    now = utc_now_iso()
    existing_resumes = conn.execute(
        "SELECT COUNT(*) AS c FROM resumes WHERE user_id = ? AND is_sample = 0",
        (user_id,),
    ).fetchone()["c"]
    if existing_resumes > 0:
        return

    # Build starter resume tailored to user's real identity
    base_sample = SAMPLE_RESUMES_DATA[0] if "design" in target_role.lower() else (
        SAMPLE_RESUMES_DATA[2] if any(k in target_role.lower() for k in ["ml", "ai", "nlp", "data sci"]) else (
            SAMPLE_RESUMES_DATA[3] if "analyst" in target_role.lower() else (
                SAMPLE_RESUMES_DATA[4] if "product manager" in target_role.lower() else SAMPLE_RESUMES_DATA[1]
            )
        )
    )

    starter = {
        "title": f"{full_name} — {target_role}",
        "template_id": base_sample["template_id"],
        "full_name": full_name,
        "email": email,
        "phone": base_sample["phone"] if is_demo_alex else "+1 (555) 234-8910",
        "location": base_sample["location"] if is_demo_alex else "Remote",
        "target_role": target_role,
        "summary": (
            base_sample["summary"]
            if is_demo_alex
            else f"{current_role} transitioning toward {target_role} with {int(experience_years)}+ years delivering high-impact user and engineering outcomes."
        ),
        "experience": base_sample["experience"],
        "education": base_sample["education"],
        "skills": base_sample["skills"][:8],
        "projects": base_sample["projects"],
        "certifications": base_sample["certifications"],
        "experience_years": experience_years,
    }
    starter["raw_text"] = resume_to_plain_text(starter)
    analysis = analyze_resume(starter, target_role=target_role)
    summary_nlp = summarize_resume(starter)

    cur = conn.execute(
        """
        INSERT INTO resumes (
            user_id, is_sample, title, template_id, full_name, email, phone, location,
            target_role, summary, experience_json, education_json, skills_json,
            projects_json, certifications_json, raw_text, source_type, ats_score,
            analysis_json, summary_json, is_primary, version, created_at, updated_at
        ) VALUES (?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'builder', ?, ?, ?, 1, 1, ?, ?)
        """,
        (
            user_id,
            starter["title"],
            starter["template_id"],
            starter["full_name"],
            starter["email"],
            starter["phone"],
            starter["location"],
            starter["target_role"],
            starter["summary"],
            json.dumps(starter["experience"]),
            json.dumps(starter["education"]),
            json.dumps(starter["skills"]),
            json.dumps(starter["projects"]),
            json.dumps(starter["certifications"]),
            starter["raw_text"],
            analysis["ats_score"],
            json.dumps(analysis),
            json.dumps(summary_nlp),
            now,
            now,
        ),
    )
    resume_id = cur.lastrowid
    conn.execute(
        "INSERT INTO resume_versions (resume_id, version_number, snapshot_json, ats_score, change_note, created_at) VALUES (?, 1, ?, ?, ?, ?)",
        (resume_id, json.dumps(starter), analysis["ats_score"], "Initial profile resume", now),
    )

    # Seed realistic notifications featuring paid courses tailored to missing skills
    courses = [dict(r) for r in conn.execute("SELECT * FROM courses").fetchall()]
    for c in courses:
        c["skill_tags"] = parse_json_col(c["skill_tags_json"], [])
    jobs = [dict(r) for r in conn.execute("SELECT * FROM jobs").fetchall()]
    for j in jobs:
        j["required_skills"] = parse_json_col(j["required_skills_json"], [])
        j["nice_to_have"] = parse_json_col(j["nice_to_have_json"], [])

    from nlp.enhancer import compute_skill_gaps

    gaps_info = compute_skill_gaps(starter, jobs, courses, target_role=target_role)
    created_notifs = 0
    for gap in gaps_info.get("missing_gaps", [])[:4]:
        course = gap.get("recommended_course")
        if course:
            conn.execute(
                """
                INSERT INTO notifications (user_id, category, title, message, skill_tag, course_id, cta_label, cta_url, is_read, created_at)
                VALUES (?, 'course_promo', ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    user_id,
                    f"Skill Boost: Close your '{gap['skill']}' gap ({gap['market_demand_pct']}% demand)",
                    f"NEXORA Skill Advisor detected '{gap['skill']}' in {gap['market_demand_pct']}% of target roles. Save ${course['price_usd'] - course['sale_price_usd']:.0f} on '{course['title']}' ({course['provider']}) — now ${course['sale_price_usd']:.0f}.",
                    gap["skill"],
                    course["id"],
                    f"Enroll · ${course['sale_price_usd']:.0f}",
                    course["url"],
                    _days_ago(created_notifs),
                ),
            )
            created_notifs += 1

    if created_notifs == 0 and courses:
        c = courses[0]
        conn.execute(
            """
            INSERT INTO notifications (user_id, category, title, message, skill_tag, course_id, cta_label, cta_url, is_read, created_at)
            VALUES (?, 'course_promo', ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                user_id,
                f"Recommended Course: {c['title']}",
                f"Accelerate toward {target_role} with {c['provider']}'s top-rated course (${c['sale_price_usd']:.0f}, down from ${c['price_usd']:.0f}).",
                (c["skill_tags"] or ["Career Growth"])[0],
                c["id"],
                f"View Course · ${c['sale_price_usd']:.0f}",
                c["url"],
                now,
            ),
        )

    # Seed realistic application pipeline for Alex demo or clean starter wishlist for new user
    if is_demo_alex:
        demo_apps = [
            (1, "Linear", "Senior Product Designer", "Applied", 94, "Submitted tailored system design portfolio.", "Portfolio review pending", _days_ago(5)),
            (2, "Notion", "Product Designer, AI Workspace", "Interview", 91, "Completed recruiter screen; case study round next.", "Tomorrow, 2:00 PM", _days_ago(9)),
            (3, "Vercel", "Staff UX Engineer", "Applied", 87, "Highlighted React + Design Systems bridge.", "Awaiting tech screen", _days_ago(4)),
            (4, "Figma", "Lead Product Designer, Systems", "Wishlist", 89, "Refine token pipeline metrics before applying.", "Add KPIs to resume", _days_ago(2)),
            (5, "Stripe", "Senior Full-Stack Engineer, Billing", "Wishlist", 78, "Strong systems overlap.", "Review job description", _days_ago(3)),
            (13, "OpenAI", "Technical Product Manager, Platform APIs", "Screening", 83, "Initial hiring manager chat scheduled.", "Friday, 11:00 AM", _days_ago(7)),
            (14, "Atlassian", "Senior Product Manager, AI Workflows", "Offer", 88, "Received verbal offer package for review.", "Compensation call", _days_ago(14)),
        ]
        for jid, comp, role, st, ms, notes, nxt, dt in demo_apps:
            conn.execute(
                """
                INSERT INTO applications (user_id, job_id, company, role, status, match_score, notes, next_step, applied_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, jid, comp, role, st, ms, notes, nxt, dt, dt),
            )
        conn.execute("INSERT OR IGNORE INTO saved_jobs (user_id, job_id, created_at) VALUES (?, 1, ?)", (user_id, now))
        conn.execute("INSERT OR IGNORE INTO saved_jobs (user_id, job_id, created_at) VALUES (?, 2, ?)", (user_id, now))

        # Starter Action Plan items for Skill Gap Analysis
        for gap in gaps_info.get("missing_gaps", [])[:2]:
            c = gap.get("recommended_course")
            conn.execute(
                """
                INSERT INTO action_plan_items (user_id, title, description, skill_tag, priority, source_section, estimated_time, status, course_id, created_at)
                VALUES (?, ?, ?, ?, ?, 'Skill Gap Analysis', ?, 'in_progress', ?, ?)
                """,
                (
                    user_id,
                    f"Master {gap['skill']} for {target_role}",
                    gap["impact_note"],
                    gap["skill"],
                    gap["priority"],
                    gap["estimated_time"],
                    c["id"] if c else None,
                    now,
                ),
            )
    else:
        # Brand new / Google user gets a clean starter action item & initial chat
        first_gap = (gaps_info.get("missing_gaps") or [None])[0]
        if first_gap:
            c = first_gap.get("recommended_course")
            conn.execute(
                """
                INSERT INTO action_plan_items (user_id, title, description, skill_tag, priority, source_section, estimated_time, status, course_id, created_at)
                VALUES (?, ?, ?, ?, ?, 'Skill Gap Analysis', ?, 'pending', ?, ?)
                """,
                (
                    user_id,
                    f"Close '{first_gap['skill']}' skill gap",
                    first_gap["impact_note"],
                    first_gap["skill"],
                    first_gap["priority"],
                    first_gap["estimated_time"],
                    c["id"] if c else None,
                    now,
                ),
            )

    # Starter AI Career Chatbot session
    chat_cur = conn.execute(
        "INSERT INTO chat_sessions (user_id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
        (user_id, f"Plan my move to {target_role}", now, now),
    )
    first_name = full_name.split()[0]
    conn.execute(
        "INSERT INTO chat_messages (session_id, role, content, created_at) VALUES (?, 'assistant', ?, ?)",
        (
            chat_cur.lastrowid,
            f"Welcome {first_name}! I reviewed your {target_role} profile (ATS score: {analysis['ats_score']}/100). Ask me about your resume audit, top job matches, skill gaps, or interview prep.",
            now,
        ),
    )


def seed_database() -> None:
    now = utc_now_iso()
    with db_session() as conn:
        # 1. Templates
        for tpl in TEMPLATES:
            conn.execute(
                """
                INSERT OR REPLACE INTO resume_templates
                (id, name, family, description, accent_color, ats_compatibility, layout_config_json, highlights_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tpl["id"],
                    tpl["name"],
                    tpl["family"],
                    tpl["description"],
                    tpl["accent_color"],
                    tpl["ats_compatibility"],
                    json.dumps(tpl["layout_config"]),
                    json.dumps(tpl["highlights"]),
                ),
            )

        # 2. Courses
        if conn.execute("SELECT COUNT(*) FROM courses").fetchone()[0] == 0:
            for c in COURSES_SEED:
                conn.execute(
                    """
                    INSERT INTO courses
                    (slug, title, provider, instructor, category, skill_tags_json, level, duration, price_usd, sale_price_usd, rating, students_count, url, description)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        c["slug"], c["title"], c["provider"], c["instructor"], c["category"],
                        json.dumps(c["skill_tags"]), c["level"], c["duration"], c["price_usd"],
                        c["sale_price_usd"], c["rating"], c["students_count"], c["url"], c["description"],
                    ),
                )

        # 3. Jobs
        if conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 0:
            for j in JOBS_SEED:
                conn.execute(
                    """
                    INSERT INTO jobs
                    (company, logo, role, role_family, seniority, work_mode, location, salary_min, salary_max, salary_display, source, source_url, posted_at, description, required_skills_json, nice_to_have_json, outcomes_json, verified)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                    """,
                    (
                        j["company"], j["logo"], j["role"], j["role_family"], j["seniority"],
                        j["work_mode"], j["location"], j["salary_min"], j["salary_max"], j["salary_display"],
                        j["source"], j["source_url"], j["posted_at"], j["description"],
                        json.dumps(j["required_skills"]), json.dumps(j["nice_to_have"]), json.dumps(j["outcomes"]),
                    ),
                )

        # 4. Trends
        if conn.execute("SELECT COUNT(*) FROM skill_trends").fetchone()[0] == 0:
            for sname, rfam, gpct, dsc, lift, summ in TRENDS_SEED:
                conn.execute(
                    "INSERT INTO skill_trends (skill_name, role_family, growth_pct, demand_score, avg_salary_lift, summary) VALUES (?, ?, ?, ?, ?, ?)",
                    (sname, rfam, gpct, dsc, lift, summ),
                )

        # 5. Sample Resumes (both DB rows & downloadable TXT/PDF files)
        if conn.execute("SELECT COUNT(*) FROM resumes WHERE is_sample = 1").fetchone()[0] == 0:
            for sample in SAMPLE_RESUMES_DATA:
                _write_sample_files(sample)
                raw = resume_to_plain_text(sample)
                sample_with_raw = {**sample, "raw_text": raw}
                analysis = analyze_resume(sample_with_raw, target_role=sample["target_role"])
                summary_nlp = summarize_resume(sample_with_raw)
                conn.execute(
                    """
                    INSERT INTO resumes (
                        user_id, is_sample, sample_slug, sample_category, title, template_id,
                        full_name, email, phone, location, target_role, summary,
                        experience_json, education_json, skills_json, projects_json,
                        certifications_json, raw_text, source_type, file_name, ats_score,
                        analysis_json, summary_json, is_primary, version, created_at, updated_at
                    ) VALUES (NULL, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'sample', ?, ?, ?, ?, 0, 1, ?, ?)
                    """,
                    (
                        sample["sample_slug"],
                        sample["sample_category"],
                        sample["title"],
                        sample["template_id"],
                        sample["full_name"],
                        sample["email"],
                        sample["phone"],
                        sample["location"],
                        sample["target_role"],
                        sample["summary"],
                        json.dumps(sample["experience"]),
                        json.dumps(sample["education"]),
                        json.dumps(sample["skills"]),
                        json.dumps(sample["projects"]),
                        json.dumps(sample["certifications"]),
                        raw,
                        f"{sample['sample_slug']}.pdf",
                        analysis["ats_score"],
                        json.dumps(analysis),
                        json.dumps(summary_nlp),
                        now,
                        now,
                    ),
                )
        else:
            # Ensure physical sample files exist even if DB was preserved
            for sample in SAMPLE_RESUMES_DATA:
                if not (SAMPLE_DIR / f"{sample['sample_slug']}.pdf").exists():
                    _write_sample_files(sample)

        # 6. Demo & Seeded Users
        demo_users = [
            ("Alex Morgan", "alex.morgan@nexora.ai", "Nexora@2026!", "Senior Product Designer", "Lead Product Designer", "New York, NY", 7.0, True),
            ("Priya Sharma", "priya.sharma@nexora.ai", "Priya@2026!", "Machine Learning Engineer II", "Senior NLP & Machine Learning Engineer", "San Francisco, CA", 5.0, False),
            ("Aarav Mehta", "aarav.mehta@nexora.ai", "Aarav@2026!", "Senior Software Engineer", "Staff Full-Stack Software Engineer", "Seattle, WA", 6.0, False),
        ]
        for fname, mail, pwd, cur_r, tgt_r, loc, exp_y, is_alex in demo_users:
            existing = conn.execute("SELECT id FROM users WHERE email = ?", (mail,)).fetchone()
            if not existing:
                u_cur = conn.execute(
                    """
                    INSERT INTO users (
                        full_name, email, password_hash, auth_provider, current_role,
                        target_role, location, experience_years, plan, bio, preferences_json, created_at, last_login_at
                    ) VALUES (?, ?, ?, 'local', ?, ?, ?, ?, 'Pro Member', ?, ?, ?, ?)
                    """,
                    (
                        fname,
                        mail,
                        hash_password(pwd),
                        cur_r,
                        tgt_r,
                        loc,
                        exp_y,
                        f"{cur_r} exploring {tgt_r} opportunities.",
                        json.dumps({"weekly_digest": True, "job_alerts": True, "course_notifications": True}),
                        now,
                        now,
                    ),
                )
                provision_user_workspace(
                    conn,
                    u_cur.lastrowid,
                    fname,
                    mail,
                    target_role=tgt_r,
                    current_role=cur_r,
                    experience_years=exp_y,
                    is_demo_alex=is_alex,
                )
