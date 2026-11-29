"""Comprehensive PDF/DOCX extraction, OCR fallback, security checks, and Groq structured parsing."""

import io
import logging
import os
import re
from typing import List, Optional

from pydantic import BaseModel, Field

from services.llm import (
    LLMProviderError,
    PROMPT_VERSIONS,
    SECURITY_PREAMBLE,
    call_llm_json,
    wrap_untrusted_data,
)

logger = logging.getLogger(__name__)

MAX_RESUME_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_EXTENSIONS = {".pdf", ".docx"}
ALLOWED_JD_EXTENSIONS = {".pdf", ".docx", ".txt"}

COMMON_SKILLS = [
    "python", "java", "javascript", "typescript", "react", "angular", "vue", "next.js",
    "django", "flask", "fastapi", "node.js", "nodejs", "express", "spring boot",
    "sql", "mysql", "postgresql", "sqlite", "mongodb", "redis", "aws", "azure", "gcp",
    "docker", "kubernetes", "ci/cd", "git", "github", "html", "css", "tailwind",
    "bootstrap", "redux", "rest api", "graphql", "microservices", "machine learning",
    "deep learning", "nlp", "data analysis", "pandas", "numpy", "scikit-learn",
    "tensorflow", "pytorch", "power bi", "tableau", "excel", "c++", "c#", "go",
    "rust", "php", "ruby", "linux", "agile", "scrum", "unit testing", "pytest",
    "jest", "selenium", "esp32", "arduino", "iot", "mqtt", "chromadb", "rag",
    "communication", "leadership", "system design", "data structures", "algorithms",
]

STUDENT_SKILL_GUIDES = {
    "docker": (
        "Containers package your code and libraries together so your app runs reliably on any laptop or cloud server.",
        ["Learn Dockerfile basics by containerizing one existing Flask/Node/React project.", "Run your app + database locally using docker-compose.yml and push the image config to GitHub."],
        "3-5 days",
    ),
    "aws": (
        "Cloud hosting services used by companies to deploy websites, databases, and APIs on real servers.",
        ["Learn core concepts: EC2 (servers), S3 (file storage), and RDS (databases).", "Deploy one backend project using Render/Railway or AWS Free Tier and add the live URL to your resume."],
        "1-2 weeks",
    ),
    "typescript": (
        "JavaScript with type checking that catches bugs early before code runs in production.",
        ["Learn basic interfaces, types, and props typing in React or Node.js.", "Convert 1 small React component or API handler from .js/.jsx to .ts/.tsx."],
        "4-7 days",
    ),
    "rest api": (
        "Standard way web and mobile apps talk to backend servers using HTTP routes (GET, POST, PUT, DELETE) and JSON.",
        ["Build CRUD endpoints with proper status codes, validation, and JWT login authentication.", "Test and document every endpoint using Postman or Swagger/OpenAPI."],
        "5-7 days",
    ),
    "ci/cd": (
        "Automated pipelines (like GitHub Actions) that run your tests and deploy code automatically when you push changes.",
        ["Add a .github/workflows/ci.yml file to run pytest or npm build on every pull request."],
        "2-3 days",
    ),
    "unit testing": (
        "Automated small tests that verify individual functions or API endpoints work without breaking existing features.",
        ["Write 8-10 tests using pytest (Python) or Jest/Vitest (JS) covering happy paths and edge cases."],
        "3-5 days",
    ),
    "pytest": (
        "Popular Python testing framework used to test backend APIs, edge cases, and business logic automatically.",
        ["Add tests for your Flask/Django routes and validation helpers with pytest fixtures."],
        "3-4 days",
    ),
    "system design": (
        "Understanding how databases, caches, APIs, and servers fit together to handle thousands of real users.",
        ["Study caching (Redis), load balancing, pagination, database indexing, and rate limiting.", "Practice drawing architecture diagrams for 2 projects you already built."],
        "1-2 weeks",
    ),
    "data structures": (
        "Core ways of organizing data (arrays, hash maps, stacks, trees, graphs) needed to pass technical coding rounds.",
        ["Solve 25+ Level 1 and Level 2 coding problems on arrays, strings, hashing, and two pointers in Coding Arena."],
        "2-3 weeks",
    ),
    "algorithms": (
        "Step-by-step problem-solving techniques (sorting, binary search, recursion, DP, BFS/DFS) tested in interviews.",
        ["Practice explaining time and space complexity (Big-O) for every solution you write."],
        "2-3 weeks",
    ),
    "kubernetes": (
        "System that manages multiple Docker containers automatically across servers for large production teams.",
        ["First master Docker, then learn Pods, Deployments, and Services locally using Minikube or Kind."],
        "1-2 weeks",
    ),
    "redis": (
        "Super-fast in-memory key-value store used for caching frequent database queries and rate limiting.",
        ["Cache a slow API response in Python/Node with a TTL (expiry) and measure response speed improvement."],
        "2-4 days",
    ),
    "graphql": (
        "API query language that lets frontend apps ask for the exact JSON fields they need in one request.",
        ["Build a small schema with 2 queries and 1 mutation on top of an existing database model."],
        "4-6 days",
    ),
    "fastapi": (
        "Modern high-speed Python API framework with automatic Swagger docs and Pydantic input validation.",
        ["Rebuild one CRUD API in FastAPI using Pydantic schemas and async endpoints."],
        "4-6 days",
    ),
    "django": (
        "Full-featured Python backend framework with built-in ORM, authentication, migrations, and admin dashboard.",
        ["Build a REST API using Django REST Framework with JWT auth and PostgreSQL/SQLite models."],
        "1-2 weeks",
    ),
    "postgresql": (
        "Production-grade relational SQL database widely preferred by engineering teams for complex queries and reliability.",
        ["Practice JOINs, GROUP BY, indexes, and connect PostgreSQL locally to a Python/Node backend."],
        "4-6 days",
    ),
    "sql": (
        "Structured Query Language used across nearly every software, backend, and analytics role to query databases.",
        ["Practice SELECT filters, JOINs, aggregations, and subqueries on sample order/user tables."],
        "5-7 days",
    ),
    "machine learning": (
        "Training data models with Scikit-Learn/PyTorch to predict outcomes or classify patterns from real datasets.",
        ["Build an end-to-end notebook + API: clean data, train/evaluate with precision/recall, and expose a /predict endpoint."],
        "2-3 weeks",
    ),
    "react": (
        "Popular frontend library for building interactive component-based web applications.",
        ["Build reusable components, manage API loading/error states cleanly, and deploy a working UI demo."],
        "1-2 weeks",
    ),
    "node.js": (
        "JavaScript runtime for building fast backend APIs, real-time apps, and server-side tools.",
        ["Create an Express REST API with validation middleware, JWT auth, and database persistence."],
        "1-2 weeks",
    ),
}


class ResumeExtractionError(Exception):
    """Controlled error raised when a resume file fails validation or extraction."""


class ResumeEducationItem(BaseModel):
    institution: str = ""
    degree: str = ""
    graduation_year: str = ""


class ResumeProjectItem(BaseModel):
    title: str = ""
    description: str = ""
    technologies: List[str] = Field(default_factory=list)


class ResumeExperienceItem(BaseModel):
    organization: str = ""
    role: str = ""
    duration: str = ""
    description: str = ""


class ATSBreakdownSchema(BaseModel):
    contact_and_links: int = Field(ge=0, le=20)
    skills_and_keywords: int = Field(ge=0, le=25)
    experience_and_projects: int = Field(ge=0, le=30)
    quantified_impact: int = Field(ge=0, le=15)
    education_and_clarity: int = Field(ge=0, le=10)


class RecommendedRoleSchema(BaseModel):
    role_title: str
    match_percentage: int = Field(ge=0, le=100)
    why_you_fit: str
    matching_skills: List[str] = Field(default_factory=list)
    missing_skills_to_add: List[str] = Field(default_factory=list)
    job_search_keywords: List[str] = Field(default_factory=list)


class SkillUpgradeItemSchema(BaseModel):
    skill_name: str
    priority: str = "High Priority"
    current_level: str = "Missing"
    simple_explanation: str
    what_you_still_need: str
    how_to_learn_steps: List[str] = Field(default_factory=list)
    estimated_time: str = "1-2 weeks"


class AdaptableJobSchema(BaseModel):
    role_title: str
    match_percentage: int = Field(ge=0, le=100)
    readiness_tag: str = "Ready with Small Upgrade"
    why_you_can_adapt: str
    matching_skills: List[str] = Field(default_factory=list)
    skills_to_upgrade_for_role: List[str] = Field(default_factory=list)
    job_search_keywords: List[str] = Field(default_factory=list)


class ATSAnalysisSchema(BaseModel):
    breakdown: ATSBreakdownSchema
    strengths: List[str] = Field(min_length=2, max_length=6)
    missing_items: List[str] = Field(min_length=2, max_length=8)
    improvement_suggestions: List[str] = Field(min_length=2, max_length=6)
    recommended_roles: List[RecommendedRoleSchema] = Field(min_length=3, max_length=6)
    skills_to_upgrade: List[SkillUpgradeItemSchema] = Field(default_factory=list)


class JDComparisonSchema(BaseModel):
    target_role_title: str
    match_percentage: int = Field(ge=0, le=100)
    readiness_label: str
    plain_english_summary: str
    matched_skills: List[str] = Field(default_factory=list)
    matched_experience_highlights: List[str] = Field(default_factory=list)
    missing_must_have_skills: List[str] = Field(default_factory=list)
    missing_good_to_have_skills: List[str] = Field(default_factory=list)
    what_you_still_require: List[str] = Field(default_factory=list)
    skills_to_upgrade: List[SkillUpgradeItemSchema] = Field(default_factory=list)
    adaptable_jobs: List[AdaptableJobSchema] = Field(default_factory=list)
    resume_action_tips: List[str] = Field(default_factory=list)


class ResumeStructuredSchema(BaseModel):
    full_name: str
    email: str = ""
    phone: str = ""
    location: str = ""
    professional_summary: str = ""
    college_university: str = ""
    degree: str = ""
    graduation_year: str = ""
    education_items: List[ResumeEducationItem] = Field(default_factory=list)
    technical_skills: List[str] = Field(default_factory=list)
    programming_languages: List[str] = Field(default_factory=list)
    frameworks: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)
    projects: List[ResumeProjectItem] = Field(default_factory=list)
    work_experience: List[ResumeExperienceItem] = Field(default_factory=list)
    internships: List[ResumeExperienceItem] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    positions_of_responsibility: List[str] = Field(default_factory=list)
    suggestions: List[str] = Field(default_factory=list)


def validate_resume_file(uploaded_file) -> str:
    """Validate extension, file size (<= 5 MB), and magic header bytes. Returns extension."""
    if not uploaded_file:
        raise ResumeExtractionError("No file provided.")

    filename = (getattr(uploaded_file, "name", "") or "").strip()
    _, ext = os.path.splitext(filename.lower())
    if ext not in ALLOWED_EXTENSIONS:
        raise ResumeExtractionError("Only PDF and DOCX files are supported.")

    size = int(getattr(uploaded_file, "size", 0) or 0)
    if size <= 0:
        raise ResumeExtractionError("Uploaded file is empty.")
    if size > MAX_RESUME_SIZE_BYTES:
        raise ResumeExtractionError("File exceeds maximum allowed size of 5 MB.")

    pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else 0
    header = uploaded_file.read(8)
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(pos)

    if ext == ".pdf" and not header.startswith(b"%PDF"):
        raise ResumeExtractionError("Invalid or corrupted PDF file header.")
    if ext == ".docx" and not header.startswith(b"PK"):
        raise ResumeExtractionError("Invalid or corrupted DOCX file header.")

    return ext


def _ocr_pdf_pages(doc) -> str:
    """OCR fallback for scanned PDFs using PyMuPDF page rendering + RapidOCR."""
    try:
        import numpy as np
        from PIL import Image
        import io
        from rapidocr_onnxruntime import RapidOCR

        ocr = RapidOCR()
        texts: List[str] = []
        for page_index in range(min(len(doc), 5)):
            pix = doc[page_index].get_pixmap(dpi=150)
            img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
            result, _ = ocr(np.array(img))
            if result:
                page_lines = [item[1] for item in result if len(item) >= 2 and item[1]]
                texts.append("\n".join(page_lines))
        return "\n\n".join(texts).strip()
    except Exception as exc:
        logger.warning("OCR fallback failed: %s", exc)
        return ""


def extract_text_from_pdf(file_path: str) -> tuple[str, str]:
    """
    Extract text from PDF via PyMuPDF with password/corruption detection and OCR fallback.
    Reads file bytes first so Windows file handles are never held on invalid PDFs.
    Returns (text, method_used).
    """
    try:
        import pymupdf

        with open(file_path, "rb") as f:
            pdf_bytes = f.read()
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:
        raise ResumeExtractionError(f"Could not open PDF file (corrupted or invalid): {str(exc)[:120]}")

    try:
        if doc.is_encrypted:
            raise ResumeExtractionError(
                "This PDF is password-protected. Please remove the password and upload an unlocked PDF."
            )
        pages_text = [page.get_text("text") or "" for page in doc]
        combined = "\n".join(pages_text).strip()
        if len(combined) >= 40:
            return combined, "pymupdf"

        # Scanned PDF fallback
        ocr_text = _ocr_pdf_pages(doc)
        if len(ocr_text.strip()) >= 20:
            return ocr_text.strip(), "ocr"
        raise ResumeExtractionError(
            "The PDF appears to be empty or unreadable even after OCR. You can fill in your details manually."
        )
    finally:
        doc.close()


def extract_text_from_docx(file_path: str) -> tuple[str, str]:
    """Extract paragraphs and table text from a DOCX file."""
    try:
        from docx import Document

        doc = Document(file_path)
    except Exception as exc:
        raise ResumeExtractionError(f"Could not open DOCX file (corrupted or invalid): {str(exc)[:120]}")

    parts: List[str] = []
    for p in doc.paragraphs:
        if p.text and p.text.strip():
            parts.append(p.text.strip())
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))

    combined = "\n".join(parts).strip()
    if len(combined) < 20:
        raise ResumeExtractionError(
            "The DOCX file contains too little text or is empty. You can fill in your details manually."
        )
    return combined, "docx"


def extract_text_from_document(file_path: str, ext: str) -> tuple[str, str]:
    ext = ext.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    if ext == ".docx":
        return extract_text_from_docx(file_path)
    raise ResumeExtractionError("Unsupported file extension.")


def extract_text_from_jd_file(uploaded_file) -> tuple[str, str]:
    """Extract clean text from an uploaded Job Description file (.pdf, .docx, or .txt)."""
    if not uploaded_file:
        raise ResumeExtractionError("No job description file provided.")

    filename = (getattr(uploaded_file, "name", "") or "").strip()
    _, ext = os.path.splitext(filename.lower())
    if ext not in ALLOWED_JD_EXTENSIONS:
        raise ResumeExtractionError("Job description files must be PDF, DOCX, or TXT.")

    size = int(getattr(uploaded_file, "size", 0) or 0)
    if size <= 0:
        raise ResumeExtractionError("Uploaded job description file is empty.")
    if size > MAX_RESUME_SIZE_BYTES:
        raise ResumeExtractionError("Job description file exceeds maximum allowed size of 5 MB.")

    raw_bytes = uploaded_file.read()
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)

    if ext == ".txt":
        text = raw_bytes.decode("utf-8", errors="ignore").strip()
        if len(text) < 20:
            raise ResumeExtractionError("Job description text file is too short.")
        return text, filename

    if ext == ".pdf":
        if not raw_bytes.startswith(b"%PDF"):
            raise ResumeExtractionError("Invalid or corrupted PDF job description file.")
        try:
            import pymupdf

            doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
            try:
                if doc.is_encrypted:
                    raise ResumeExtractionError("PDF is password-protected.")
                combined = "\n".join(page.get_text("text") or "" for page in doc).strip()
                if len(combined) < 20:
                    combined = _ocr_pdf_pages(doc)
            finally:
                doc.close()
        except ResumeExtractionError:
            raise
        except Exception as exc:
            raise ResumeExtractionError(f"Could not read JD PDF: {str(exc)[:120]}")
        if len(combined) < 20:
            raise ResumeExtractionError("Could not extract readable text from the uploaded JD PDF.")
        return combined, filename

    # .docx
    if not raw_bytes.startswith(b"PK"):
        raise ResumeExtractionError("Invalid or corrupted DOCX job description file.")
    try:
        from docx import Document

        doc = Document(io.BytesIO(raw_bytes))
        parts: List[str] = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
        combined = "\n".join(parts).strip()
    except Exception as exc:
        raise ResumeExtractionError(f"Could not read JD DOCX: {str(exc)[:120]}")
    if len(combined) < 20:
        raise ResumeExtractionError("Uploaded JD DOCX contains too little text.")
    return combined, filename


def parse_resume_text(text: str) -> dict:
    """Deterministic regex/heuristic parser (used as offline fallback or when AI consent is false)."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    name = lines[0][:150] if lines else ""

    email_match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", text)
    email = email_match.group(0) if email_match else ""

    phone_match = re.search(r"(\+?\d[\d \-\(\)]{8,15}\d)", text)
    phone = phone_match.group(0) if phone_match else ""

    text_lower = text.lower()
    found_skills = sorted(set(skill for skill in COMMON_SKILLS if skill in text_lower))

    edu_lines = []
    capture = False
    for line in lines:
        low = line.lower()
        if "education" in low:
            capture = True
            continue
        if capture and any(k in low for k in ["experience", "projects", "skills", "certifications", "achievements"]):
            capture = False
        if capture or any(k in low for k in ["university", "college", "b.tech", "b.e", "bachelor", "master", "degree"]):
            edu_lines.append(line)
    education = "\n".join(edu_lines[:8])

    proj_lines = []
    capture = False
    for line in lines:
        low = line.lower()
        if low.startswith("projects") or low == "projects":
            capture = True
            continue
        if capture and any(k in low for k in ["experience", "education", "skills", "certifications", "achievements"]):
            capture = False
        if capture:
            proj_lines.append(line)
    projects = "\n".join(proj_lines[:15])

    score = compute_resume_score(
        email=email,
        phone=phone,
        skills=found_skills,
        education=education,
        projects=projects,
        experience="",
    )
    suggestions = build_resume_suggestions(email, phone, found_skills, education, projects)

    return {
        "full_name": name,
        "name": name,
        "email": email,
        "phone": phone,
        "location": "",
        "professional_summary": "",
        "college_university": "",
        "degree": "",
        "graduation_year": "",
        "technical_skills": ", ".join(found_skills),
        "programming_languages": "",
        "frameworks": "",
        "technologies": "",
        "skills": ", ".join(found_skills),
        "education": education,
        "projects": projects,
        "work_experience": "",
        "internships": "",
        "certifications": "",
        "achievements": "",
        "positions_of_responsibility": "",
        "score": score,
        "suggestions": " ".join(suggestions),
        "structured_json": {},
    }


def compute_resume_score(
    *,
    email: str,
    phone: str,
    skills: List[str],
    education: str,
    projects: str,
    experience: str,
    raw_text: str = "",
    graduation_year: str = "",
) -> float:
    """Realistic deterministic ATS score (0-100) checking links, metrics, completeness, and skills."""
    score = 15
    if email:
        score += 7
    if phone:
        score += 6
    low_raw = (raw_text or "").lower()
    if "linkedin.com" in low_raw or "github.com" in low_raw:
        score += 7
    if skills:
        score += min(len(skills) * 2, 20)
    if education:
        score += 8
    if graduation_year:
        score += 4
    if projects:
        score += 12
    if experience:
        score += 11
    # Reward quantified impact (numbers with %, ms, users, x, etc.)
    combined_impact = f"{projects}\n{experience}"
    if re.search(r"\b\d+\s*(%|x|ms|s|users|requests|accuracy|hours|days|km)\b", combined_impact.lower()):
        score += 10
    return float(min(score, 100))


def _build_skill_upgrade_guides(missing_skill_names: List[str], target_label: str = "target software roles") -> List[dict]:
    """Produce student-friendly skill upgrade steps for any missing or weak skills."""
    guides: List[dict] = []
    seen = set()
    for idx, skill_name in enumerate(missing_skill_names):
        cleaned = str(skill_name or "").strip()
        if not cleaned or cleaned.lower() in seen:
            continue
        seen.add(cleaned.lower())
        low = cleaned.lower()
        matched_entry = STUDENT_SKILL_GUIDES.get(low)
        if not matched_entry:
            for key, entry in STUDENT_SKILL_GUIDES.items():
                if key in low or low in key:
                    matched_entry = entry
                    break
        if matched_entry:
            simple_exp, steps, est_time = matched_entry
        else:
            simple_exp = f"{cleaned} is a practical industry skill listed in {target_label} to build, test, or ship reliable work."
            steps = [
                f"Learn the core syntax and 2-3 real interview use cases of {cleaned}.",
                f"Apply {cleaned} in one small mini-project and add a measurable bullet point + GitHub link to your resume.",
            ]
            est_time = "5-7 days"

        guides.append({
            "skill_name": cleaned,
            "priority": "High Priority" if idx < 3 else ("Medium Priority" if idx < 5 else "Good to Have"),
            "current_level": "Missing",
            "simple_explanation": simple_exp,
            "what_you_still_need": f"Add hands-on project or internship evidence demonstrating {cleaned} for {target_label}.",
            "how_to_learn_steps": steps,
            "estimated_time": est_time,
        })
    return guides[:6]


def build_fallback_ats_analysis(parsed: dict, raw_text: str = "") -> dict:
    """Deterministic fallback ATS breakdown, missing items, and eligible job roles."""
    email = parsed.get("email", "")
    phone = parsed.get("phone", "")
    grad_year = parsed.get("graduation_year", "")
    location = parsed.get("location", "")
    projects = parsed.get("projects", "")
    experience = parsed.get("work_experience", "") or parsed.get("internships", "")
    skills_str = parsed.get("skills") or parsed.get("technical_skills") or ""
    skills = [s.strip() for s in skills_str.split(",") if s.strip()]
    low_all = f"{raw_text}\n{skills_str}\n{projects}\n{experience}".lower()

    has_links = ("github.com" in low_all) or ("linkedin.com" in low_all)
    has_metrics = bool(re.search(r"\b\d+\s*(%|x|ms|users|requests|accuracy)\b", f"{projects} {experience}".lower()))

    contact_pts = (6 if email else 0) + (5 if phone else 0) + (4 if location else 0) + (5 if has_links else 0)
    skills_pts = min(25, len(skills) * 2)
    exp_pts = (15 if projects else 0) + (15 if experience else 0)
    impact_pts = 13 if has_metrics else 4
    edu_pts = (6 if parsed.get("education") else 0) + (4 if grad_year else 0)
    total = min(100, contact_pts + skills_pts + exp_pts + impact_pts + edu_pts)

    missing = []
    if not has_links:
        missing.append("Missing clickable GitHub and LinkedIn profile links.")
    if not grad_year:
        missing.append("Graduation year (and CGPA/percentage) is missing in Education.")
    if not location:
        missing.append("City/Location is not listed in contact header.")
    if not has_metrics:
        missing.append("Projects and internships lack quantified impact metrics (e.g., '% improvement', 'latency ms', 'users served').")
    if email.lower().endswith("@gamil.com"):
        missing.append(f"Possible email typo detected ('{email}' — check if '@gmail.com' was intended).")
    if not parsed.get("work_experience"):
        missing.append("No full-time work experience yet (expected for fresher/student — highlight internship outcomes strongly).")
    if "docker" not in low_all and "aws" not in low_all and "deployment" not in low_all:
        missing.append("Cloud/Deployment keywords (Docker, AWS, CI/CD, live hosted links) are missing.")

    strengths = []
    if len(skills) >= 6:
        strengths.append(f"Strong technical skill coverage ({len(skills)} skills detected).")
    if projects:
        strengths.append("Hands-on project portfolio demonstrating practical implementation.")
    if experience:
        strengths.append("Relevant internship experience included.")
    if parsed.get("certifications") or parsed.get("achievements"):
        strengths.append("Certifications and hackathons strengthen fresher credibility.")
    if not strengths:
        strengths.append("Basic resume structure is present.")

    suggestions = [
        "Add GitHub repository links for your top projects and a LinkedIn URL.",
        "Rewrite project and internship bullets with measurable outcomes (e.g., 'Reduced latency by 30%', 'Handled 500+ records').",
        "Include graduation year, CGPA, and deployed demo URLs.",
    ]

    roles = []
    if any(k in low_all for k in ["react", "html", "css", "javascript", "flask", "django", "sql"]):
        roles.append({
            "role_title": "Full Stack Developer (Fresher / Intern)",
            "match_percentage": 84,
            "why_you_fit": "Web internships plus frontend (React/HTML/CSS/JS/Tailwind) and backend (Python/Flask/SQL) projects align directly.",
            "matching_skills": [s for s in ["Python", "Flask", "React", "JavaScript", "HTML", "CSS", "MySQL", "Tailwind CSS"] if s.lower() in low_all],
            "missing_skills_to_add": ["REST API", "Docker", "Unit Testing"],
            "job_search_keywords": ["Full Stack Intern", "Python React Developer", "Junior Web Developer"],
        })
    if any(k in low_all for k in ["python", "flask", "mysql", "mongodb", "sql"]):
        roles.append({
            "role_title": "Python / Backend Developer (Entry Level)",
            "match_percentage": 80,
            "why_you_fit": "Experience with Python, Flask, MySQL, MongoDB, and database/API tasks from internships.",
            "matching_skills": [s for s in ["Python", "Flask", "MySQL", "MongoDB", "Git", "pytest"] if s.lower() in low_all],
            "missing_skills_to_add": ["FastAPI", "Redis", "AWS"],
            "job_search_keywords": ["Python Developer Fresher", "Junior Backend Engineer", "Flask Developer"],
        })
    if any(k in low_all for k in ["react", "html", "css", "tailwind", "javascript"]):
        roles.append({
            "role_title": "Frontend Developer (React)",
            "match_percentage": 78,
            "why_you_fit": "Responsive UI internship background with React, Tailwind CSS, HTML, and CSS.",
            "matching_skills": [s for s in ["React", "JavaScript", "HTML", "CSS", "Tailwind CSS"] if s.lower() in low_all],
            "missing_skills_to_add": ["TypeScript", "CI/CD", "Unit Testing"],
            "job_search_keywords": ["Frontend Developer Intern", "React JS Fresher", "UI Developer"],
        })
    if any(k in low_all for k in ["esp32", "iot", "sensor", "embedded"]):
        roles.append({
            "role_title": "Embedded / IoT Engineer (Trainee)",
            "match_percentage": 75,
            "why_you_fit": "ESP32 and sensor integration project demonstrates real-time hardware-software problem solving.",
            "matching_skills": [s for s in ["ESP32", "IoT", "Python"] if s.lower() in low_all],
            "missing_skills_to_add": ["Embedded C/C++", "MQTT", "I2C/SPI/UART"],
            "job_search_keywords": ["IoT Engineer Fresher", "Embedded Systems Intern", "Hardware-Software Trainee"],
        })
    if any(k in low_all for k in ["mediapipe", "pandas", "numpy", "machine learning"]):
        roles.append({
            "role_title": "AI / ML / Computer Vision Intern",
            "match_percentage": 72,
            "why_you_fit": "Real-time MediaPipe gesture recognition project plus NumPy/Pandas/Matplotlib skills.",
            "matching_skills": [s for s in ["Python", "MediaPipe", "NumPy", "Pandas", "Matplotlib"] if s.lower() in low_all],
            "missing_skills_to_add": ["Machine Learning", "FastAPI", "Docker"],
            "job_search_keywords": ["ML Intern", "Computer Vision Intern", "AI Trainee"],
        })
    if not roles:
        roles.append({
            "role_title": "Software Engineer Trainee / Graduate",
            "match_percentage": 70,
            "why_you_fit": "Core computer science degree and project work.",
            "matching_skills": skills[:6],
            "missing_skills_to_add": ["Data Structures", "Algorithms", "System Design"],
            "job_search_keywords": ["Software Engineer Fresher", "Graduate Engineer Trainee"],
        })

    gap_candidates: List[str] = []
    for role in roles[:3]:
        gap_candidates.extend(role.get("missing_skills_to_add") or [])
    if not gap_candidates:
        gap_candidates = ["Data Structures", "REST API", "Docker", "AWS", "Unit Testing"]

    return {
        "ats_score": total,
        "breakdown": {
            "contact_and_links": contact_pts,
            "skills_and_keywords": skills_pts,
            "experience_and_projects": exp_pts,
            "quantified_impact": impact_pts,
            "education_and_clarity": edu_pts,
        },
        "strengths": strengths,
        "missing_items": missing or ["Add quantified results and portfolio links to push score above 90."],
        "improvement_suggestions": suggestions,
        "recommended_roles": roles[:5],
        "skills_to_upgrade": _build_skill_upgrade_guides(gap_candidates, "your recommended entry-level roles"),
    }


def generate_ats_insights_with_groq(raw_text: str, parsed: dict, user=None) -> dict:
    """Use GroqCloud to compute realistic ATS evaluation, missing items, and eligible job roles."""
    resume_snapshot = (
        f"Name: {parsed.get('full_name', '')}\n"
        f"Email: {parsed.get('email', '')} | Phone: {parsed.get('phone', '')} | Location: {parsed.get('location', '')}\n"
        f"Summary: {parsed.get('professional_summary', '')}\n"
        f"Education: {parsed.get('education', '')} (Grad Year: {parsed.get('graduation_year', '')})\n"
        f"Skills: {parsed.get('skills') or parsed.get('technical_skills', '')}\n"
        f"Projects:\n{parsed.get('projects', '')}\n"
        f"Work Experience:\n{parsed.get('work_experience', '')}\n"
        f"Internships:\n{parsed.get('internships', '')}\n"
        f"Certifications:\n{parsed.get('certifications', '')}\n"
        f"Achievements:\n{parsed.get('achievements', '')}\n"
        f"Positions of Responsibility:\n{parsed.get('positions_of_responsibility', '')}\n"
        f"Raw Text Snippet:\n{(raw_text or '')[:3000]}"
    )
    wrapped = wrap_untrusted_data("untrusted_resume", resume_snapshot, max_chars=7000)

    messages = [
        {
            "role": "system",
            "content": (
                f"{SECURITY_PREAMBLE}\n"
                "You are an honest, strict ATS (Applicant Tracking System) & Student Career Mentor.\n"
                "Evaluate the candidate's resume inside <untrusted_resume> strictly and realistically.\n"
                "Do NOT inflate scores (100/100 is almost never given unless a resume has zero gaps, quantified metrics, "
                "GitHub/LinkedIn links, clear graduation year, and strong keywords).\n"
                "Identify EVERY concrete missing item (e.g. missing GitHub/LinkedIn URLs, missing graduation year/CGPA, "
                "any email domain typos like gamil.com, lack of quantified impact %, missing cloud/testing/deployment keywords, "
                "empty work experience or positions of responsibility).\n"
                "Recommend 4 to 6 adaptable job roles/internships the candidate can apply or adapt into RIGHT NOW based on "
                "their actual projects, internships, and skills.\n"
                "Also provide 4 to 6 'skills_to_upgrade' items written in simple, beginner-friendly English so ANY student "
                "can clearly understand what the skill is, why they need it, what is still missing on their resume, "
                "and 2 concrete steps + estimated time to learn it.\n"
                "Return strictly valid JSON matching the exact keys."
            ),
        },
        {
            "role": "user",
            "content": (
                "Analyze this resume and return JSON with EXACTLY these keys:\n"
                '{"breakdown": {"contact_and_links": 0-20, "skills_and_keywords": 0-25, '
                '"experience_and_projects": 0-30, "quantified_impact": 0-15, "education_and_clarity": 0-10}, '
                '"strengths": ["..."], "missing_items": ["..."], "improvement_suggestions": ["..."], '
                '"recommended_roles": [{"role_title": "", "match_percentage": 0-100, "why_you_fit": "", '
                '"matching_skills": [], "missing_skills_to_add": [], "job_search_keywords": []}], '
                '"skills_to_upgrade": [{"skill_name": "", "priority": "High Priority", "current_level": "Missing", '
                '"simple_explanation": "", "what_you_still_need": "", "how_to_learn_steps": ["..."], "estimated_time": "1 week"}]}\n\n'
                f"{wrapped}"
            ),
        },
    ]

    try:
        validated, _ = call_llm_json(
            messages=messages,
            schema_model=ATSAnalysisSchema,
            user=user,
            feature="resume_ats_analysis",
            temperature=0.2,
            max_tokens=2800,
        )
        data = validated.model_dump()
        bd = data["breakdown"]
        total_score = (
            bd["contact_and_links"]
            + bd["skills_and_keywords"]
            + bd["experience_and_projects"]
            + bd["quantified_impact"]
            + bd["education_and_clarity"]
        )
        data["ats_score"] = min(100, max(0, int(total_score)))
        if not data.get("skills_to_upgrade"):
            gap_candidates = []
            for role in data.get("recommended_roles", [])[:3]:
                gap_candidates.extend(role.get("missing_skills_to_add") or [])
            data["skills_to_upgrade"] = _build_skill_upgrade_guides(gap_candidates)
        return data
    except LLMProviderError as exc:
        logger.warning("Groq ATS analysis fell back to deterministic analyzer: %s", exc.message)
        return build_fallback_ats_analysis(parsed, raw_text=raw_text)


def build_fallback_jd_comparison(
    raw_text: str,
    parsed: dict,
    jd_text: str,
    target_role: str = "",
) -> dict:
    """Deterministic fallback skill-gap and adaptable-jobs comparison when AI consent is off or Groq is unavailable."""
    skills_str = parsed.get("skills") or parsed.get("technical_skills") or ""
    projects = parsed.get("projects", "")
    experience = parsed.get("work_experience", "") or parsed.get("internships", "")
    resume_lower = f"{raw_text}\n{skills_str}\n{projects}\n{experience}\n{parsed.get('education', '')}".lower()
    jd_lower = (jd_text or "").lower()

    resume_skills = [s for s in COMMON_SKILLS if s in resume_lower]
    jd_skills = [s for s in COMMON_SKILLS if s in jd_lower]

    if not jd_skills:
        jd_skills = list(dict.fromkeys(
            tok.lower()
            for tok in re.findall(r"\b(?:React|Python|Java|SQL|Docker|AWS|Git|Django|Flask|FastAPI|TypeScript|JavaScript|Node\.js|MongoDB|PostgreSQL|Kubernetes)\b", jd_text, flags=re.I)
        ))

    def _fmt_skill(tok: str) -> str:
        return tok.upper() if tok in ("aws", "gcp", "sql", "iot", "rag", "html", "css", "ci/cd", "nlp") else tok.title()

    matched = [_fmt_skill(s) for s in jd_skills if s in resume_lower]
    missing = [_fmt_skill(s) for s in jd_skills if s not in resume_lower]

    if jd_skills:
        pct = int(round((len(matched) / len(jd_skills)) * 100))
        pct = min(96, max(20 if resume_skills else 10, int(pct * 0.8 + (20 if (projects or experience) else 5))))
    else:
        pct = 62 if resume_skills else 40

    if pct >= 80:
        readiness = "Strong Fit"
    elif pct >= 60:
        readiness = "Good Fit – Minor Skill Gaps"
    elif pct >= 40:
        readiness = "Moderate Fit – Targeted Upskilling Needed"
    else:
        readiness = "Early Match – Build Core Requirements First"

    first_line = next((l.strip() for l in jd_text.splitlines() if l.strip()), "")
    resolved_role = (target_role or first_line[:90] or "Target Role from Job Description").strip()

    fallback_ats = build_fallback_ats_analysis(parsed, raw_text=raw_text)
    adaptable = [
        {
            "role_title": r["role_title"],
            "match_percentage": r["match_percentage"],
            "readiness_tag": "Apply Now" if r["match_percentage"] >= 78 else "Ready with Small Upgrade",
            "why_you_can_adapt": r["why_you_fit"],
            "matching_skills": r.get("matching_skills") or [],
            "skills_to_upgrade_for_role": r.get("missing_skills_to_add") or [],
            "job_search_keywords": r.get("job_search_keywords") or [],
        }
        for r in fallback_ats.get("recommended_roles", [])
    ]

    what_required = []
    if missing:
        what_required.append(f"Core technical tools listed in this job description that are not yet shown on your resume: {', '.join(missing[:6])}.")
    if "experience" in jd_lower and not parsed.get("work_experience") and not parsed.get("internships"):
        what_required.append("Practical internship or real-world project collaboration experience matching the responsibilities in the JD.")
    if any(k in jd_lower for k in ("deploy", "cloud", "aws", "docker", "production")) and not any(k in resume_lower for k in ("aws", "docker", "azure", "gcp", "render", "vercel")):
        what_required.append("Live deployment or cloud hosting proof (e.g., Dockerized app, AWS/Render demo URL, and GitHub link).")
    if any(k in jd_lower for k in ("test", "pytest", "jest", "unit test")) and not any(k in resume_lower for k in ("pytest", "jest", "selenium", "test")):
        what_required.append("Automated testing proof (add unit or API tests with pytest/Jest and highlight them on your resume).")
    if not what_required:
        what_required.append("Quantified project outcomes (metrics such as latency reduced, users served, or test accuracy) matching this JD.")

    split_at = max(1, (len(missing) + 1) // 2) if missing else 0
    must_have = missing[:split_at]
    good_to_have = missing[split_at:]
    upgrade_targets = missing if missing else ["REST API", "Docker", "Unit Testing", "AWS"]

    summary = (
        f"Your resume matches roughly {pct}% of this job description ({len(matched)} overlapping technical keywords detected). "
        + (
            f"You already cover {', '.join(matched[:5]) or 'core foundational coursework'}. Focus next on learning {', '.join(missing[:3])} so recruiters see direct readiness."
            if missing
            else "Your core skills match well — sharpen your project metrics and role keywords before applying."
        )
    )

    return {
        "target_role_title": resolved_role,
        "match_percentage": pct,
        "readiness_label": readiness,
        "plain_english_summary": summary,
        "matched_skills": matched[:12],
        "matched_experience_highlights": [
            line for line in [
                f"Projects listed demonstrate applied building: {projects[:180]}..." if projects else "",
                f"Internship / experience alignment: {experience[:180]}..." if experience else "",
            ] if line
        ] or ["Foundational academic background and extracted resume skills."],
        "missing_must_have_skills": must_have,
        "missing_good_to_have_skills": good_to_have,
        "what_you_still_require": what_required,
        "skills_to_upgrade": _build_skill_upgrade_guides(upgrade_targets, resolved_role),
        "adaptable_jobs": adaptable[:5],
        "resume_action_tips": [
            "Match exact skill names and phrases from the job description in your Skills and Projects sections (only for tools you genuinely used).",
            "Add GitHub repositories, live demo links, and measurable numbers (for example: 'Built 6 REST APIs' or 'Improved load speed by 30%').",
            "Explore the Adaptable Jobs listed below — you already have most skills needed to apply or bridge within 1-2 weeks.",
        ],
    }


def compare_resume_with_jd_with_groq(
    raw_text: str,
    parsed: dict,
    jd_text: str,
    target_role: str = "",
    rag_context_text: str = "",
    user=None,
) -> tuple[dict, str]:
    """Compare candidate resume against a target Job Description via Groq and return (comparison_dict, ai_mode)."""
    resume_snapshot = (
        f"Candidate Name: {parsed.get('full_name', '')}\n"
        f"Education: {parsed.get('education', '')} (Grad Year: {parsed.get('graduation_year', '')})\n"
        f"Summary: {parsed.get('professional_summary', '')}\n"
        f"Skills: {parsed.get('skills') or parsed.get('technical_skills', '')}\n"
        f"Programming Languages: {parsed.get('programming_languages', '')}\n"
        f"Frameworks: {parsed.get('frameworks', '')}\n"
        f"Technologies: {parsed.get('technologies', '')}\n"
        f"Projects:\n{parsed.get('projects', '')}\n"
        f"Work Experience:\n{parsed.get('work_experience', '')}\n"
        f"Internships:\n{parsed.get('internships', '')}\n"
        f"Certifications:\n{parsed.get('certifications', '')}\n"
        f"Achievements:\n{parsed.get('achievements', '')}\n"
        f"Raw Resume Snippet:\n{(raw_text or '')[:2600]}"
    )
    if rag_context_text:
        resume_snapshot += f"\n\nRetrieved ChromaDB Resume Evidence:\n{rag_context_text[:1800]}"

    wrapped_resume = wrap_untrusted_data("untrusted_resume", resume_snapshot, max_chars=7500)
    wrapped_jd = wrap_untrusted_data("untrusted_job_description", jd_text, max_chars=6000)

    messages = [
        {
            "role": "system",
            "content": (
                f"{SECURITY_PREAMBLE}\n"
                "You are an honest, encouraging Technical Career Coach & ATS Specialist helping college students and job seekers.\n"
                "Compare the candidate resume in <untrusted_resume> with the target job description in <untrusted_job_description>.\n"
                "Rules:\n"
                "1. NEVER claim the candidate already knows a skill unless it is actually written in the resume.\n"
                "2. Clearly list matched skills, missing must-have skills, missing good-to-have skills, and 'what_you_still_require' (specific technical, project, experience, or certification items needed before applying).\n"
                "3. Write 'plain_english_summary' and 'skills_to_upgrade' in clear, encouraging, everyday student-friendly English — explain what each missing skill actually IS in simple terms, what the student still needs to prove, 2-3 concrete learning steps/mini-project ideas, and realistic estimated time.\n"
                "4. Suggest 4 to 6 'adaptable_jobs' based on the student's actual resume strengths (both direct fits they can apply for now and adjacent roles they can adapt into with 1-2 small upgrades), explaining plainly why they can adapt.\n"
                "5. Return strictly valid JSON matching the exact schema keys."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Optional target role label provided by student: {target_role or 'Infer from Job Description'}\n\n"
                "Return JSON matching this exact structure:\n"
                '{"target_role_title": "", "match_percentage": 0, "readiness_label": "", "plain_english_summary": "", '
                '"matched_skills": [], "matched_experience_highlights": [], '
                '"missing_must_have_skills": [], "missing_good_to_have_skills": [], '
                '"what_you_still_require": [], '
                '"skills_to_upgrade": [{"skill_name": "", "priority": "High Priority", "current_level": "Missing", '
                '"simple_explanation": "", "what_you_still_need": "", "how_to_learn_steps": ["..."], "estimated_time": "1 week"}], '
                '"adaptable_jobs": [{"role_title": "", "match_percentage": 0, "readiness_tag": "Ready with Small Upgrade", '
                '"why_you_can_adapt": "", "matching_skills": [], "skills_to_upgrade_for_role": [], "job_search_keywords": []}], '
                '"resume_action_tips": []}\n\n'
                f"{wrapped_resume}\n\n{wrapped_jd}"
            ),
        },
    ]

    try:
        validated, _ = call_llm_json(
            messages=messages,
            schema_model=JDComparisonSchema,
            user=user,
            feature="resume_jd_comparison",
            temperature=0.2,
            max_tokens=3200,
        )
        data = validated.model_dump()
        if not data.get("skills_to_upgrade"):
            combined_gaps = (data.get("missing_must_have_skills") or []) + (data.get("missing_good_to_have_skills") or [])
            data["skills_to_upgrade"] = _build_skill_upgrade_guides(combined_gaps, data.get("target_role_title") or "this job")
        if not data.get("adaptable_jobs"):
            fallback = build_fallback_jd_comparison(raw_text, parsed, jd_text, target_role=target_role)
            data["adaptable_jobs"] = fallback["adaptable_jobs"]
        return data, "groq"
    except LLMProviderError as exc:
        logger.warning("Groq JD comparison fell back to deterministic analyzer: %s", exc.message)
        return build_fallback_jd_comparison(raw_text, parsed, jd_text, target_role=target_role), "deterministic_fallback"


def build_resume_suggestions(email: str, phone: str, skills: List[str], education: str, projects: str) -> List[str]:
    suggestions = []
    if not email:
        suggestions.append("Add a professional email address.")
    if not phone:
        suggestions.append("Include a contact phone number.")
    if len(skills) < 5:
        suggestions.append("List more relevant technical skills, languages, and frameworks.")
    if not projects:
        suggestions.append("Add a projects section highlighting problem statements, tech stack, and measurable impact.")
    if not education:
        suggestions.append("Add an education section with institution, degree, and graduation year.")
    if not suggestions:
        suggestions.append("Resume structure looks solid. Quantify outcomes in projects and internships for stronger impact.")
    return suggestions


def extract_structured_with_groq(raw_text: str, user=None) -> dict:
    """Use central Groq LLM service to extract comprehensive structured resume JSON."""
    prompt_ver = PROMPT_VERSIONS["resume_extraction"]
    wrapped = wrap_untrusted_data("untrusted_resume", raw_text, max_chars=9000)

    messages = [
        {
            "role": "system",
            "content": (
                f"{SECURITY_PREAMBLE}\n"
                f"Prompt version: {prompt_ver}.\n"
                "You are an accurate resume information extractor. Extract ONLY facts explicitly present "
                "in the resume inside <untrusted_resume>. NEVER invent, guess, or fabricate missing fields; "
                "use empty string '' or empty list [] when information is absent. Return valid JSON."
            ),
        },
        {
            "role": "user",
            "content": (
                "Extract structured resume fields from the resume text below into a JSON object with EXACTLY these keys:\n"
                '{"full_name": "", "email": "", "phone": "", "location": "", "professional_summary": "", '
                '"college_university": "", "degree": "", "graduation_year": "", '
                '"education_items": [{"institution": "", "degree": "", "graduation_year": ""}], '
                '"technical_skills": [], "programming_languages": [], "frameworks": [], "technologies": [], '
                '"projects": [{"title": "", "description": "", "technologies": []}], '
                '"work_experience": [{"organization": "", "role": "", "duration": "", "description": ""}], '
                '"internships": [{"organization": "", "role": "", "duration": "", "description": ""}], '
                '"certifications": [], "achievements": [], "positions_of_responsibility": [], "suggestions": []}\n\n'
                f"{wrapped}"
            ),
        },
    ]

    try:
        validated, _ = call_llm_json(
            messages=messages,
            schema_model=ResumeStructuredSchema,
            user=user,
            feature="resume_extraction",
            temperature=0.1,
            max_tokens=2600,
        )
        data = validated.model_dump()
        all_skills = list(
            dict.fromkeys(
                [
                    s.strip()
                    for s in (
                        data["technical_skills"]
                        + data["programming_languages"]
                        + data["frameworks"]
                        + data["technologies"]
                    )
                    if s and s.strip()
                ]
            )
        )
        edu_text = "\n".join(
            f"{e['degree']} - {e['institution']} ({e['graduation_year']})".strip(" -()")
            for e in data["education_items"]
            if any(e.values())
        )
        if not edu_text and (data["college_university"] or data["degree"]):
            edu_text = f"{data['degree']} - {data['college_university']} ({data['graduation_year']})".strip(" -()")

        proj_text = "\n\n".join(
            f"{p['title']}: {p['description']}"
            + (f" [Tech: {', '.join(p['technologies'])}]" if p["technologies"] else "")
            for p in data["projects"]
            if p["title"] or p["description"]
        )
        exp_text = "\n\n".join(
            f"{w['role']} at {w['organization']} ({w['duration']}): {w['description']}".strip(" ():")
            for w in data["work_experience"]
            if any(w.values())
        )
        intern_text = "\n\n".join(
            f"{w['role']} at {w['organization']} ({w['duration']}): {w['description']}".strip(" ():")
            for w in data["internships"]
            if any(w.values())
        )

        score = compute_resume_score(
            email=data["email"],
            phone=data["phone"],
            skills=all_skills,
            education=edu_text,
            projects=proj_text,
            experience=exp_text or intern_text,
        )
        suggestions = data["suggestions"] or build_resume_suggestions(
            data["email"], data["phone"], all_skills, edu_text, proj_text
        )

        return {
            "full_name": data["full_name"][:150],
            "name": data["full_name"][:150],
            "email": data["email"][:150],
            "phone": data["phone"][:50],
            "location": data["location"][:150],
            "professional_summary": data["professional_summary"],
            "college_university": data["college_university"][:200],
            "degree": data["degree"][:150],
            "graduation_year": data["graduation_year"][:30],
            "technical_skills": ", ".join(data["technical_skills"]),
            "programming_languages": ", ".join(data["programming_languages"]),
            "frameworks": ", ".join(data["frameworks"]),
            "technologies": ", ".join(data["technologies"]),
            "skills": ", ".join(all_skills),
            "education": edu_text,
            "projects": proj_text,
            "work_experience": exp_text,
            "internships": intern_text,
            "certifications": "\n".join(data["certifications"]),
            "achievements": "\n".join(data["achievements"]),
            "positions_of_responsibility": "\n".join(data["positions_of_responsibility"]),
            "score": score,
            "suggestions": " ".join(suggestions),
            "structured_json": data,
        }
    except LLMProviderError as exc:
        logger.warning("Groq resume extraction fell back to deterministic parser: %s", exc.message)
        fallback = parse_resume_text(raw_text)
        fallback["suggestions"] = f"{fallback['suggestions']} (AI extraction skipped: {exc.message})"
        return fallback
