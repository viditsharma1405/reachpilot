"""Generates a SAMPLE resume PDF for tests and demos. The person is fictional."""
import pymupdf

SAMPLE_RESUME_TEXT = """Aarav Sharma
Bengaluru, India | aarav.sample@example.com | linkedin.com/in/aarav-sample | github.com/aarav-sample

EDUCATION
Indian Institute of Technology Madras | B.Tech in Computer Science | 2022 - 2026

EXPERIENCE
Software Engineering Intern | Acme Analytics | May 2025 - Jul 2025
- Built REST APIs in Python and FastAPI backed by PostgreSQL for an internal reporting tool.
- Added Docker-based CI/CD pipelines with GitHub Actions.

PROJECTS
AgentDesk - multi-agent research assistant
- Built a multi-agent system with LangGraph and RAG over PDFs using embeddings and pgvector.
- Served LLM responses through a FastAPI backend with a React frontend.
OpenTrace - lightweight observability dashboard
- Collected OpenTelemetry traces into ClickHouse and visualised them in React and TypeScript.

SKILLS
Languages: Python, TypeScript, Go, SQL
Frameworks: FastAPI, React, Next.js, LangChain
Tools: Docker, Kubernetes, AWS, PostgreSQL, Redis

INTERESTS
AI agents, developer tools, open source
"""


def make_pdf(text: str = SAMPLE_RESUME_TEXT) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(pymupdf.Rect(50, 50, 560, 800), text, fontsize=9.5, fontname="helv")
    data = doc.tobytes()
    doc.close()
    return data


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "sample_resume.pdf"
    with open(out, "wb") as fh:
        fh.write(make_pdf())
    print("wrote", out)
