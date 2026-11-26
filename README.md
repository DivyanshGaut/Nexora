# NEXORA — AI Career Intelligence Platform

Full-stack career intelligence platform built with a **React + TypeScript + Vite + Tailwind CSS** frontend (`frontend/`) and a **Python + Flask + SQLite + NumPy NLP** backend (`backend/`).

## Folder Structure

```
NEXORA/
├── backend/
│   ├── app.py                  # Flask API server & blueprint registration
│   ├── config.py               # Environment & secret key configuration
│   ├── db.py                   # SQLite relational schema & session context
│   ├── seed.py                 # Realistic DB seeder & sample resume PDF/TXT generator
│   ├── test_api.py             # Automated end-to-end backend & NLP test suite
│   ├── requirements.txt        # Python dependencies
│   ├── nlp/                    # NLP Engine (Skill ontology, parser, audit, TextRank, TF-IDF matcher)
│   ├── routes/                 # Modular API blueprints (auth, resumes, jobs, career, notifications)
│   ├── utils/                  # Strong auth (PBKDF2 + JWT + rate limiting) & ATS PDF exporter
│   ├── sample_resumes/         # 5 downloadable sample resumes (.pdf & .txt)
│   └── data/                   # SQLite database (auto-created on startup)
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.ts          # Proxies /api -> http://127.0.0.1:5000
    └── src/
        ├── api/client.ts       # Typed REST client with Bearer token auth
        ├── types/index.ts      # Shared TypeScript domain interfaces
        ├── components/         # Modular UI views (Auth, Dashboard, Resume Studio, Jobs, Career, Tracker, Notifications)
        └── styles/             # Theme & enhancement styles
```

## Key Capabilities

- **Strong Authentication & Google Sign-In**: PBKDF2-SHA256 (`600,000` iterations) password hashing, 6-rule password strength policy, brute-force rate limiting, signed HMAC-SHA256 JWT sessions with revocation, Forgot/Reset Password verification, and Google Sign-In (`/api/auth/google`).
- **Dynamic Personalized Overview**: Displays the logged-in user's exact name, career readiness, ATS score, application pipeline, and TF-IDF matched jobs.
- **System Skill-Improvement Notifications**: Bell Notification Center delivering personalized system recommendations for paid courses matched to your NLP-detected skill gaps.
- **AI Resume Studio**:
  - **Create Resume**: 5-step builder, sample resume loader, template switcher, version history & restore, real ATS PDF/TXT export.
  - **Resume Templates**: 6 ATS-tested templates filterable by family and directly applicable to your resume.
  - **Resume Analyzer**: Real `.pdf`, `.docx`, `.txt`, `.md` file upload + sample resume & text audit using NLP (ATS, impact quantification, action-verb strength, Flesch-Kincaid readability, keyword coverage).
  - **Resume Summarization**: TextRank (PageRank over sentence TF-IDF graph) + MMR extractive summarization & career theme extraction.
  - **Resume Comparison & Enhancement**: Side-by-side NLP diff and STAR/XYZ bullet rewriting.
- **Job Intelligence**: TF-IDF + skill ontology semantic job ranking, explainable match reasons, JD Analyzer, Multi-label Job Classifier, and Resume Similarity Checker.
- **Career Intelligence**:
  - **Skill Gap Analysis & Career Action Plan**: Benchmarks your resume against target roles, recommends paid courses, and provides a persistent interactive **Action Plan** (`Add to action plan`, track Pending / In Progress / Completed, add custom milestones).
  - **Trending Skills, Career Path Prediction, Interview Question Generator, AI Career Chatbot** (multi-session SQLite history).

## Running Locally

### 1. Start the Backend (`http://127.0.0.1:5000`)
```bash
cd backend
pip install -r requirements.txt
python app.py
```

### 2. Start the Frontend (`http://localhost:8443`)
```bash
cd frontend
npm install
npm run dev
```

### Seeded Demo Accounts (or register your own / use Google Sign-In)
- `alex.morgan@nexora.ai` / `Nexora@2026!`
- `priya.sharma@nexora.ai` / `Priya@2026!`
- `aarav.mehta@nexora.ai` / `Aarav@2026!`
