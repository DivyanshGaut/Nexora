import math
import re
from collections import Counter
from typing import Iterable

import numpy as np

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "by", "can",
    "could", "did", "do", "does", "doing", "done", "for", "from", "had", "has",
    "have", "having", "he", "her", "here", "hers", "him", "his", "how", "i",
    "if", "in", "into", "is", "it", "its", "itself", "just", "me", "more",
    "most", "my", "no", "nor", "not", "of", "on", "once", "only", "or", "other",
    "our", "ours", "out", "over", "own", "same", "she", "should", "so", "some",
    "such", "than", "that", "the", "their", "theirs", "them", "then", "there",
    "these", "they", "this", "those", "through", "to", "too", "under", "until",
    "up", "very", "was", "we", "were", "what", "when", "where", "which", "while",
    "who", "whom", "why", "will", "with", "would", "you", "your", "yours",
    "across", "using", "used", "within", "via", "also", "including", "ensure",
    "make", "made", "work", "working", "team", "teams", "role", "experience",
    "years", "year", "strong", "ability", "skills", "skill", "knowledge",
}

# Canonical skill -> (category, [aliases])
SKILL_ONTOLOGY: dict[str, tuple[str, list[str]]] = {
    # Design & UX
    "Figma": ("Design & UX", ["figma"]),
    "Design Systems": ("Design & UX", ["design systems", "design system", "component library", "ui kit"]),
    "UX Research": ("Design & UX", ["ux research", "user research", "usability testing", "user interviews"]),
    "Product Design": ("Design & UX", ["product design", "ui/ux", "ux/ui", "end-to-end design"]),
    "Prototyping": ("Design & UX", ["prototyping", "interactive prototypes", "prototype"]),
    "Framer": ("Design & UX", ["framer", "framer motion"]),
    "Wireframing": ("Design & UX", ["wireframing", "wireframes", "user flows"]),
    "Accessibility": ("Design & UX", ["accessibility", "wcag", "a11y", "inclusive design"]),
    "Information Architecture": ("Design & UX", ["information architecture", "ia", "taxonomy"]),
    "Interaction Design": ("Design & UX", ["interaction design", "ixd", "micro-interactions"]),
    "AI Prototyping": ("Design & UX", ["ai prototyping", "ai interfaces", "generative ui", "ai-first design"]),

    # Frontend & Web
    "React": ("Frontend & Web", ["react", "reactjs", "react.js", "react 19"]),
    "TypeScript": ("Frontend & Web", ["typescript", "ts"]),
    "JavaScript": ("Frontend & Web", ["javascript", "js", "es6", "ecmascript"]),
    "Next.js": ("Frontend & Web", ["next.js", "nextjs"]),
    "HTML/CSS": ("Frontend & Web", ["html", "css", "html5", "css3", "scss", "sass"]),
    "Tailwind CSS": ("Frontend & Web", ["tailwind", "tailwindcss", "tailwind css"]),
    "GraphQL": ("Frontend & Web", ["graphql", "apollo"]),
    "REST APIs": ("Frontend & Web", ["rest api", "rest apis", "restful", "openapi", "swagger"]),
    "Web Performance": ("Frontend & Web", ["web performance", "core web vitals", "lighthouse"]),
    "Testing": ("Frontend & Web", ["jest", "vitest", "playwright", "cypress", "pytest", "unit testing"]),

    # Backend & Systems
    "Python": ("Backend & Systems", ["python", "python3"]),
    "Node.js": ("Backend & Systems", ["node.js", "nodejs", "express", "expressjs"]),
    "FastAPI": ("Backend & Systems", ["fastapi"]),
    "Flask": ("Backend & Systems", ["flask"]),
    "Django": ("Backend & Systems", ["django"]),
    "Go": ("Backend & Systems", ["golang"]),
    "Java": ("Backend & Systems", ["java", "spring boot"]),
    "SQL": ("Backend & Systems", ["sql", "mysql", "sqlite", "t-sql"]),
    "PostgreSQL": ("Backend & Systems", ["postgresql", "postgres"]),
    "Redis": ("Backend & Systems", ["redis", "caching"]),
    "MongoDB": ("Backend & Systems", ["mongodb", "nosql"]),
    "Microservices": ("Backend & Systems", ["microservices", "distributed systems", "service-oriented"]),
    "System Design": ("Backend & Systems", ["system design", "scalable architecture", "high availability"]),

    # AI, ML & NLP
    "Machine Learning": ("AI & ML", ["machine learning", "ml"]),
    "Deep Learning": ("AI & ML", ["deep learning", "neural networks", "pytorch", "tensorflow"]),
    "PyTorch": ("AI & ML", ["pytorch", "torch"]),
    "TensorFlow": ("AI & ML", ["tensorflow", "keras"]),
    "NLP": ("AI & ML", ["nlp", "natural language processing", "text mining", "computational linguistics"]),
    "LLMs": ("AI & ML", ["llm", "llms", "large language models", "gpt", "gemini", "claude"]),
    "RAG": ("AI & ML", ["rag", "retrieval augmented generation", "vector search", "embeddings"]),
    "Transformers": ("AI & ML", ["transformers", "hugging face", "huggingface", "bert"]),
    "Scikit-learn": ("AI & ML", ["scikit-learn", "sklearn"]),
    "SpaCy": ("AI & ML", ["spacy", "nltk"]),
    "LangChain": ("AI & ML", ["langchain", "langgraph", "llamaindex"]),
    "MLOps": ("AI & ML", ["mlops", "mlflow", "model serving", "feature store", "model monitoring"]),
    "Prompt Engineering": ("AI & ML", ["prompt engineering", "llm evaluation", "evals"]),

    # Data & Analytics
    "Data Analysis": ("Data & Analytics", ["data analysis", "data literacy", "analytics", "business intelligence"]),
    "Pandas": ("Data & Analytics", ["pandas", "numpy"]),
    "A/B Testing": ("Data & Analytics", ["a/b testing", "experimentation", "hypothesis testing", "ab testing"]),
    "Tableau": ("Data & Analytics", ["tableau", "power bi", "powerbi"]),
    "Looker": ("Data & Analytics", ["looker", "lookml"]),
    "Snowflake": ("Data & Analytics", ["snowflake", "bigquery", "redshift"]),
    "dbt": ("Data & Analytics", ["dbt", "data modeling", "etl", "elt"]),
    "Spark": ("Data & Analytics", ["apache spark", "pyspark", "spark"]),
    "Statistics": ("Data & Analytics", ["statistics", "statistical modeling", "causal inference", "regression"]),
    "Data Storytelling": ("Data & Analytics", ["data storytelling", "executive reporting", "data visualization"]),

    # Cloud & DevOps
    "AWS": ("Cloud & DevOps", ["aws", "amazon web services", "ec2", "s3", "lambda"]),
    "GCP": ("Cloud & DevOps", ["gcp", "google cloud"]),
    "Docker": ("Cloud & DevOps", ["docker", "containers", "containerization"]),
    "Kubernetes": ("Cloud & DevOps", ["kubernetes", "k8s", "helm"]),
    "CI/CD": ("Cloud & DevOps", ["ci/cd", "github actions", "gitlab ci", "jenkins"]),
    "Terraform": ("Cloud & DevOps", ["terraform", "infrastructure as code", "iac"]),

    # Product & Leadership
    "Product Strategy": ("Product & Strategy", ["product strategy", "roadmapping", "roadmap", "vision"]),
    "Product Management": ("Product & Strategy", ["product management", "prd", "product requirements", "discovery"]),
    "Agile": ("Product & Strategy", ["agile", "scrum", "kanban", "sprint planning"]),
    "Go-to-Market": ("Product & Strategy", ["go-to-market", "gtm", "product launch"]),
    "Cross-Functional Leadership": ("Leadership", ["cross-functional", "stakeholder alignment", "mentoring", "leadership"]),
    "Systems Thinking": ("Product & Strategy", ["systems thinking", "platform thinking"]),
}

ROLE_BENCHMARKS: dict[str, dict] = {
    "Product Design": {
        "titles": ["product designer", "ux designer", "ui/ux", "design lead", "ux engineer", "design systems"],
        "core_skills": ["Product Design", "Figma", "Design Systems", "UX Research", "Prototyping", "Accessibility", "AI Prototyping", "Data Analysis"],
        "nice_to_have": ["Framer", "React", "HTML/CSS", "SQL", "Data Storytelling", "Cross-Functional Leadership"],
        "ladder": ["Product Designer", "Senior Product Designer", "Staff Product Designer", "Lead / Principal Product Designer"],
    },
    "Software Engineering": {
        "titles": ["software engineer", "full-stack", "fullstack", "frontend", "backend", "web developer", "platform engineer"],
        "core_skills": ["TypeScript", "React", "Python", "Node.js", "PostgreSQL", "REST APIs", "Docker", "System Design", "Testing"],
        "nice_to_have": ["Next.js", "AWS", "Kubernetes", "CI/CD", "Redis", "GraphQL", "FastAPI"],
        "ladder": ["Software Engineer", "Senior Software Engineer", "Staff Software Engineer", "Principal Engineer"],
    },
    "AI / ML & NLP": {
        "titles": ["machine learning", "ml engineer", "ai engineer", "nlp", "data scientist", "applied scientist"],
        "core_skills": ["Python", "Machine Learning", "PyTorch", "NLP", "LLMs", "Transformers", "Scikit-learn", "RAG", "Docker"],
        "nice_to_have": ["MLOps", "FastAPI", "LangChain", "AWS", "Spark", "TensorFlow", "Prompt Engineering"],
        "ladder": ["ML Engineer", "Senior ML / NLP Engineer", "Staff AI Engineer", "Principal AI Architect"],
    },
    "Data & Analytics": {
        "titles": ["data analyst", "analytics engineer", "product analyst", "business intelligence", "bi analyst"],
        "core_skills": ["SQL", "Python", "Pandas", "Data Analysis", "A/B Testing", "Tableau", "Statistics", "Data Storytelling"],
        "nice_to_have": ["dbt", "Snowflake", "Looker", "Spark", "Product Strategy"],
        "ladder": ["Data Analyst", "Senior Product Analyst", "Staff Analytics Engineer", "Head of Analytics"],
    },
    "Product Management": {
        "titles": ["product manager", "pm", "technical product manager", "group product manager"],
        "core_skills": ["Product Strategy", "Product Management", "Data Analysis", "SQL", "A/B Testing", "Agile", "Cross-Functional Leadership", "Go-to-Market"],
        "nice_to_have": ["LLMs", "Prompt Engineering", "UX Research", "Python", "Data Storytelling"],
        "ladder": ["Product Manager", "Senior Product Manager", "Group Product Manager", "VP / Director of Product"],
    },
}

STRONG_ACTION_VERBS = {
    "accelerated", "architected", "automated", "built", "championed", "consolidated",
    "crafted", "created", "decreased", "delivered", "deployed", "designed", "developed",
    "directed", "drove", "elevated", "eliminated", "engineered", "established", "evaluated",
    "executed", "expanded", "facilitated", "formulated", "generated", "grew", "headed",
    "implemented", "improved", "increased", "initiated", "innovated", "integrated",
    "launched", "led", "mentored", "migrated", "modernized", "negotiated", "optimized",
    "orchestrated", "overhauled", "owned", "partnered", "pioneered", "produced",
    "quantified", "rebuilt", "redesigned", "reduced", "refactored", "researched",
    "revamped", "scaled", "shipped", "simplified", "spearheaded", "standardized",
    "streamlined", "structured", "supervised", "synthesized", "transformed", "unified",
    "validated",
}

WEAK_PHRASES = [
    "responsible for", "worked on", "helped with", "assisted with", "assisted in",
    "tasked with", "involved in", "handled", "participated in", "duties included",
    "did ", "made ", "worked as", "support for", "try to",
]

# Precompile alias regexes carefully for boundary accuracy (especially C++, .NET, AI/ML, Go)
_COMPILED_SKILL_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = []
for _canonical, (_cat, _aliases) in SKILL_ONTOLOGY.items():
    for _alias in _aliases:
        escaped = re.escape(_alias)
        pattern = re.compile(rf"(?<![A-Za-z0-9_]){escaped}(?![A-Za-z0-9_])", re.IGNORECASE)
        _COMPILED_SKILL_PATTERNS.append((_canonical, _cat, pattern))


def extract_skills(text: str) -> list[str]:
    if not text:
        return []
    found: list[str] = []
    seen: set[str] = set()
    for canonical, _cat, pat in _COMPILED_SKILL_PATTERNS:
        if canonical not in seen and pat.search(text):
            seen.add(canonical)
            found.append(canonical)
    return found


def extract_skills_with_categories(text: str) -> list[dict[str, str]]:
    if not text:
        return []
    results: list[dict[str, str]] = []
    seen: set[str] = set()
    for canonical, cat, pat in _COMPILED_SKILL_PATTERNS:
        if canonical not in seen and pat.search(text):
            seen.add(canonical)
            results.append({"name": canonical, "category": cat})
    return results


def tokenize(text: str, remove_stopwords: bool = True, include_bigrams: bool = False) -> list[str]:
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9\+\.#\-]{1,}", (text or "").lower())
    if remove_stopwords:
        tokens = [t for t in tokens if t not in STOPWORDS and len(t) > 1]
    if not include_bigrams or len(tokens) < 2:
        return tokens
    bigrams = [f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1)]
    return tokens + bigrams


def split_sentences(text: str) -> list[str]:
    if not text:
        return []
    # Normalize bullet markers and newlines into clean sentence boundaries
    cleaned = re.sub(r"[•▪◦●■►]+", ". ", text)
    cleaned = re.sub(r"\n+", ". ", cleaned)
    parts = re.split(r"(?<=[.!?])\s+|\s*\.\s+(?=[A-Z0-9])", cleaned)
    sentences: list[str] = []
    for p in parts:
        s = re.sub(r"\s+", " ", p).strip(" .-\t")
        if len(s.split()) >= 5:
            sentences.append(s)
    return sentences


def tfidf_cosine_similarity(text_a: str, text_b: str, corpus: Iterable[str] = ()) -> float:
    docs = [text_a or "", text_b or "", *(corpus or [])]
    tokenized = [tokenize(d, remove_stopwords=True, include_bigrams=True) for d in docs]
    if not tokenized[0] or not tokenized[1]:
        return 0.0

    vocab: dict[str, int] = {}
    df: Counter[str] = Counter()
    for doc_tokens in tokenized:
        unique = set(doc_tokens)
        for tok in unique:
            df[tok] += 1
            if tok not in vocab:
                vocab[tok] = len(vocab)

    n_docs = len(tokenized)
    dim = len(vocab)
    if dim == 0:
        return 0.0

    def vectorize(tokens: list[str]) -> np.ndarray:
        vec = np.zeros(dim, dtype=np.float64)
        counts = Counter(tokens)
        total = max(len(tokens), 1)
        for tok, cnt in counts.items():
            idx = vocab.get(tok)
            if idx is not None:
                tf = cnt / total
                idf = math.log((1 + n_docs) / (1 + df[tok])) + 1.0
                vec[idx] = tf * idf
        norm = np.linalg.norm(vec)
        return vec / norm if norm > 0 else vec

    va = vectorize(tokenized[0])
    vb = vectorize(tokenized[1])
    score = float(np.dot(va, vb))
    return max(0.0, min(1.0, score))


def infer_role_family(text_or_role: str) -> str:
    lower = (text_or_role or "").lower()
    best_family = "Product Design"
    best_hits = -1
    for family, meta in ROLE_BENCHMARKS.items():
        hits = sum(2 for title in meta["titles"] if title in lower)
        skills = extract_skills(text_or_role)
        hits += sum(1 for sk in skills if sk in meta["core_skills"])
        if hits > best_hits:
            best_hits = hits
            best_family = family
    return best_family
