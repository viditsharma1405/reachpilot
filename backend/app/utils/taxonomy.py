"""Controlled vocabularies shared by the resume parser and the matching engine.

Canonicalising skills ("Postgres", "postgresql" -> "PostgreSQL") is what lets plain
set-overlap work well on a small dataset, and keeps matching explainable.
"""
import re

# canonical skill -> aliases (lower-case). Canonical name is always also an alias.
SKILLS: dict[str, list[str]] = {
    "Python": ["python", "python3"],
    "JavaScript": ["javascript", "js", "es6"],
    "TypeScript": ["typescript", "ts"],
    "Java": ["java"],
    "Kotlin": ["kotlin"],
    "Swift": ["swift", "swiftui"],
    "Go": ["go", "golang"],
    "Rust": ["rust"],
    "C++": ["c++", "cpp"],
    "C": ["c"],
    "C#": ["c#", ".net", "dotnet"],
    "Ruby": ["ruby", "ruby on rails", "rails"],
    "PHP": ["php", "laravel"],
    "Scala": ["scala"],
    "Elixir": ["elixir"],
    "Haskell": ["haskell"],
    "Dart": ["dart"],
    "SQL": ["sql"],
    "React": ["react", "react.js", "reactjs"],
    "Next.js": ["next.js", "nextjs"],
    "React Native": ["react native"],
    "Flutter": ["flutter"],
    "Android": ["android"],
    "iOS": ["ios"],
    "Vue": ["vue", "vue.js", "vuejs"],
    "Angular": ["angular"],
    "Node.js": ["node", "node.js", "nodejs", "express", "express.js"],
    "FastAPI": ["fastapi"],
    "Django": ["django"],
    "Flask": ["flask"],
    "Spring Boot": ["spring", "spring boot"],
    "GraphQL": ["graphql"],
    "REST APIs": ["rest", "rest api", "rest apis", "restful"],
    "gRPC": ["grpc"],
    "Microservices": ["microservices", "microservice"],
    "Distributed Systems": ["distributed systems", "distributed system"],
    "System Design": ["system design"],
    "PostgreSQL": ["postgresql", "postgres"],
    "MySQL": ["mysql"],
    "MongoDB": ["mongodb", "mongo"],
    "Redis": ["redis"],
    "Kafka": ["kafka"],
    "Elasticsearch": ["elasticsearch"],
    "ClickHouse": ["clickhouse"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "AWS": ["aws", "amazon web services"],
    "GCP": ["gcp", "google cloud"],
    "Azure": ["azure"],
    "Terraform": ["terraform"],
    "CI/CD": ["ci/cd", "github actions", "jenkins"],
    "Linux": ["linux"],
    "Observability": ["observability", "opentelemetry", "monitoring", "prometheus", "grafana"],
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning", "dl", "neural networks"],
    "NLP": ["nlp", "natural language processing"],
    "Computer Vision": ["computer vision", "cv", "opencv"],
    "Speech AI": ["speech recognition", "asr", "text to speech", "tts", "speech ai", "voice ai"],
    "LLMs": ["llm", "llms", "large language models", "gpt", "generative ai", "genai", "gen ai"],
    "RAG": ["rag", "retrieval augmented generation", "retrieval-augmented generation"],
    "AI Agents": ["ai agents", "agents", "agentic", "multi-agent", "multi agent", "langgraph", "crewai", "autogen"],
    "LangChain": ["langchain"],
    "PyTorch": ["pytorch", "torch"],
    "TensorFlow": ["tensorflow", "keras"],
    "Scikit-learn": ["scikit-learn", "sklearn"],
    "Hugging Face": ["hugging face", "huggingface", "transformers"],
    "Embeddings": ["embeddings", "sentence transformers", "sentence-transformers", "vector database", "pgvector", "faiss", "pinecone"],
    "MLOps": ["mlops", "model deployment", "model serving"],
    "Data Engineering": ["data engineering", "etl", "data pipelines", "airflow", "spark", "dbt"],
    "Data Analysis": ["data analysis", "pandas", "numpy", "analytics", "excel"],
    "Data Science": ["data science"],
    "Statistics": ["statistics"],
    "Product Management": ["product management", "product manager", "pm"],
    "UI/UX Design": ["ui/ux", "ux", "ui design", "figma", "product design"],
    "Growth Marketing": ["growth", "growth marketing", "seo", "performance marketing"],
    "Sales": ["sales", "b2b sales", "business development"],
    "Payments": ["payments", "upi", "payment gateway"],
    "Security": ["security", "cybersecurity", "appsec", "infosec"],
    "Blockchain": ["blockchain", "web3", "solidity", "ethereum"],
    "Open Source": ["open source", "open-source", "oss"],
    "Developer Tools": ["developer tools", "devtools", "sdk", "cli"],
    "Testing": ["testing", "qa", "selenium", "test automation", "pytest", "jest"],
    "Embedded Systems": ["embedded", "embedded systems", "firmware", "iot"],
    "Robotics": ["robotics", "ros"],
}

_ALIAS_TO_CANON: dict[str, str] = {}
for canon, aliases in SKILLS.items():
    _ALIAS_TO_CANON[canon.lower()] = canon
    for a in aliases:
        _ALIAS_TO_CANON[a] = canon

# Single-letter / very ambiguous aliases are only accepted when the user types them
# as an explicit skill, never when scanning free text.
_AMBIGUOUS_IN_TEXT = {"c", "go", "ml", "cv", "ts", "js", "dl", "pm", "rest", "ios", "agents", "growth", "sales", "spring", "node", "security", "testing", "cli", "sdk", "qa", "ux", "excel", "analytics", "embedded"}


def canonical_skill(raw: str) -> str:
    key = raw.strip().lower()
    return _ALIAS_TO_CANON.get(key, raw.strip())


def canonical_skills(raw: list[str]) -> list[str]:
    seen, out = set(), []
    for r in raw:
        c = canonical_skill(r)
        if c and c.lower() not in seen:
            seen.add(c.lower())
            out.append(c)
    return out


def skills_in_text(text: str, strict: bool = True) -> list[str]:
    """Find canonical skills mentioned in free text (word-boundary match)."""
    low = " " + text.lower() + " "
    found: dict[str, int] = {}
    for alias, canon in _ALIAS_TO_CANON.items():
        if strict and alias in _AMBIGUOUS_IN_TEXT:
            continue
        pattern = r"(?<![a-z0-9+#.])" + re.escape(alias) + r"(?![a-z0-9+#])"
        m = re.search(pattern, low)
        if m and canon not in found:
            found[canon] = m.start()
    return [c for c, _ in sorted(found.items(), key=lambda kv: kv[1])]


# Industries used for startups, with keywords that count as interest in them.
INDUSTRIES: dict[str, list[str]] = {
    "AI / ML": ["ai", "artificial intelligence", "machine learning", "ml", "llm", "llms", "genai", "generative ai", "deep learning", "nlp", "ai agents", "computer vision", "speech ai", "data science", "rag"],
    "Developer Tools": ["developer tools", "devtools", "open source", "apis", "api", "testing", "devops", "infrastructure", "cloud", "observability", "developer experience"],
    "SaaS": ["saas", "b2b", "b2b saas", "enterprise software", "productivity", "crm", "hr tech", "workflow automation", "no-code", "low-code"],
    "Fintech": ["fintech", "payments", "finance", "banking", "investing", "trading", "lending", "insurance", "insurtech", "wealth", "crypto", "upi"],
    "HealthTech": ["healthtech", "health", "healthcare", "medtech", "wellness", "fitness", "biotech"],
    "EdTech": ["edtech", "education", "learning", "upskilling", "teaching"],
    "Consumer Tech": ["consumer", "consumer tech", "social", "commerce", "e-commerce", "ecommerce", "quick commerce", "marketplace", "d2c", "content", "media", "gaming", "creator economy", "mobility"],
    "Data & Analytics": ["data", "analytics", "data engineering", "data infrastructure", "business intelligence", "bi"],
    "Climate & Energy": ["climate", "climate tech", "ev", "electric vehicles", "energy", "sustainability"],
    "Deep Tech": ["deep tech", "space", "spacetech", "robotics", "hardware", "semiconductors", "drones"],
}


def industries_for_terms(terms: list[str]) -> set[str]:
    out: set[str] = set()
    for t in terms:
        tl = t.strip().lower()
        if not tl:
            continue
        for ind, kws in INDUSTRIES.items():
            if tl == ind.lower() or tl in kws or any(k == tl or (len(k) > 3 and k in tl) for k in kws):
                out.add(ind)
    return out


# Role families: which skills / industries make a startup relevant for a target role.
ROLE_FAMILIES: dict[str, dict] = {
    "Software Engineer": {"aliases": ["software engineer", "sde", "software developer", "full stack", "full-stack", "fullstack", "swe", "engineer", "developer"], "skills": ["Python", "JavaScript", "TypeScript", "Java", "Go", "React", "Node.js", "PostgreSQL", "System Design", "Distributed Systems"], "industries": []},
    "Backend Engineer": {"aliases": ["backend", "back-end", "backend engineer", "api engineer"], "skills": ["Python", "Go", "Java", "Node.js", "PostgreSQL", "Distributed Systems", "Microservices", "Kafka", "Redis", "REST APIs", "FastAPI", "Django", "Rust", "Elixir", "Haskell"], "industries": ["Fintech", "Developer Tools", "SaaS"]},
    "Frontend Engineer": {"aliases": ["frontend", "front-end", "frontend engineer", "ui engineer", "web developer"], "skills": ["React", "TypeScript", "JavaScript", "Next.js", "Vue", "Angular", "UI/UX Design"], "industries": ["SaaS", "Consumer Tech", "Developer Tools"]},
    "Mobile Engineer": {"aliases": ["mobile", "android", "ios", "mobile engineer", "app developer"], "skills": ["Kotlin", "Swift", "Flutter", "React Native", "Android", "iOS", "Dart"], "industries": ["Consumer Tech", "Fintech", "HealthTech", "EdTech"]},
    "AI/ML Engineer": {"aliases": ["ai engineer", "ml engineer", "machine learning engineer", "ai/ml", "ai/ml engineer", "applied scientist", "research engineer", "llm engineer", "genai engineer", "ai"], "skills": ["Machine Learning", "Deep Learning", "LLMs", "NLP", "PyTorch", "RAG", "AI Agents", "Computer Vision", "Speech AI", "Hugging Face", "Embeddings", "MLOps", "LangChain"], "industries": ["AI / ML"]},
    "Data Scientist": {"aliases": ["data scientist", "data science", "data analyst", "analyst", "analytics"], "skills": ["Python", "SQL", "Statistics", "Machine Learning", "Data Analysis", "Data Science"], "industries": ["AI / ML", "Fintech", "Data & Analytics", "HealthTech"]},
    "Data Engineer": {"aliases": ["data engineer", "analytics engineer"], "skills": ["Data Engineering", "SQL", "Kafka", "Python", "ClickHouse", "PostgreSQL"], "industries": ["Data & Analytics", "AI / ML"]},
    "DevOps / Platform Engineer": {"aliases": ["devops", "sre", "platform engineer", "infrastructure", "cloud engineer", "site reliability"], "skills": ["Docker", "Kubernetes", "AWS", "GCP", "Terraform", "CI/CD", "Linux", "Observability"], "industries": ["Developer Tools", "SaaS"]},
    "Product Manager": {"aliases": ["product manager", "pm", "apm", "associate product manager", "product"], "skills": ["Product Management", "Data Analysis", "UI/UX Design"], "industries": []},
    "Product Designer": {"aliases": ["designer", "product designer", "ui/ux designer", "ux designer", "design"], "skills": ["UI/UX Design"], "industries": ["Consumer Tech", "SaaS"]},
    "Founder's Office / Generalist": {"aliases": ["founder's office", "founders office", "generalist", "chief of staff", "business analyst", "strategy", "operations"], "skills": ["Data Analysis", "Product Management", "Sales", "Growth Marketing"], "industries": []},
    "Growth / Marketing": {"aliases": ["growth", "marketing", "growth marketer", "content"], "skills": ["Growth Marketing", "Data Analysis"], "industries": ["Consumer Tech", "SaaS", "EdTech"]},
    "Security Engineer": {"aliases": ["security", "security engineer", "appsec"], "skills": ["Security", "Linux", "Go", "Python"], "industries": ["Developer Tools", "Fintech"]},
}


def role_family(raw_role: str) -> str | None:
    rl = raw_role.strip().lower()
    if not rl:
        return None
    for fam, spec in ROLE_FAMILIES.items():
        if rl == fam.lower():
            return fam
    best, best_len = None, 0
    for fam, spec in ROLE_FAMILIES.items():
        for a in spec["aliases"]:
            if a in rl and len(a) > best_len:
                best, best_len = fam, len(a)
    return best


# Normalised city names for Indian startup hubs.
CITY_ALIASES = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai", "navi mumbai": "Mumbai",
    "delhi": "Delhi NCR", "new delhi": "Delhi NCR", "delhi ncr": "Delhi NCR", "ncr": "Delhi NCR",
    "gurugram": "Delhi NCR", "gurgaon": "Delhi NCR", "noida": "Delhi NCR",
    "hyderabad": "Hyderabad", "chennai": "Chennai", "pune": "Pune", "kolkata": "Kolkata",
    "ahmedabad": "Ahmedabad", "jaipur": "Jaipur", "remote": "Remote", "kochi": "Kochi",
}


def normalise_city(raw: str) -> str:
    rl = raw.strip().lower()
    for alias, city in CITY_ALIASES.items():
        if alias == rl or alias in rl:
            return city
    return raw.strip().title()


def norm_org(name: str) -> str:
    """Normalise an organisation name for equality checks (schools, companies)."""
    n = name.lower()
    n = re.sub(r"\(.*?\)", " ", n)
    n = re.sub(r"[^a-z0-9 ]", " ", n)
    n = re.sub(r"\b(the|of|pvt|ltd|private|limited|inc|technologies|technology|india|llp)\b", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def iit_like_key(name: str) -> str | None:
    """Collapse 'Indian Institute of Technology, Bombay' and 'IIT Bombay' to the same key."""
    n = re.sub(r"[^a-z0-9 ]", " ", re.sub(r"\(.*?\)", " ", name.lower()))
    n = re.sub(r"\b(of|the|and)\b", " ", n)
    n = re.sub(r"\s+", " ", n).strip()
    m = re.search(r"\b(iit|nit|iiit|iim|bits)\b\s*([a-z]+)?", n)
    if m:
        if m.group(1) == "bits":
            return "bits pilani"  # BITS campuses (Pilani, Goa, Hyderabad) share the BITS Pilani alumni identity
        return f"{m.group(1)} {m.group(2) or ''}".strip()
    m = re.search(r"indian institute (technology|management|information technology)\s*([a-z]+)?", n)
    if m:
        kind = {"technology": "iit", "management": "iim", "information technology": "iiit"}[m.group(1)]
        return f"{kind} {m.group(2) or ''}".strip()
    m = re.search(r"national institute technology\s*([a-z]+)?", n)
    if m:
        return f"nit {m.group(1) or ''}".strip()
    m = re.search(r"birla institute technology science", n)
    if m:
        return "bits pilani"
    return None


def same_org(a: str, b: str) -> bool:
    ka, kb = iit_like_key(a), iit_like_key(b)
    if ka and kb:
        return ka == kb
    na, nb = norm_org(a), norm_org(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    short, long_ = sorted((na, nb), key=len)
    return len(short) >= 5 and re.search(r"\b" + re.escape(short) + r"\b", long_) is not None
