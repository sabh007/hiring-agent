import json
import re
from python.app.agent import parse_candidate_profile
from python.app.schemas import CandidateProfile


def extract_candidate_profile(raw_text: str, candidate_id: str) -> CandidateProfile:
    """Extract candidate profile using LangChain agent.

    Args:
        raw_text: The resume text.
        candidate_id: Unique identifier for the candidate.
    Returns:
        CandidateProfile instance.
    """
    return parse_candidate_profile(raw_text, candidate_id)

def run_regex_fallback_extraction(text: str, candidate_id: str) -> CandidateProfile:
    # Deterministic parsing using regular expressions
    name = "Candidate"
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    if lines:
        name = lines[0]
        # Filter typical resume headers like "Resume", "CV", "Curriculum Vitae"
        if name.lower() in ["resume", "cv", "curriculum vitae", "profile", "summary"] and len(lines) > 1:
            name = lines[1]
    
    # 1. Email extraction
    email = ""
    email_match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", text)
    if email_match:
        email = email_match.group(0)

    # 2. Phone extraction
    phone = ""
    phone_match = re.search(r"(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}", text)
    if phone_match:
        phone = phone_match.group(0)

    # 3. GitHub & LinkedIn
    linkedin = ""
    li_match = re.search(r"(https?://)?(www\.)?linkedin\.com/in/[\w\-]+", text, re.IGNORECASE)
    if li_match:
        linkedin = li_match.group(0)

    github = ""
    gh_match = re.search(r"(https?://)?(www\.)?github\.com/[\w\-]+", text, re.IGNORECASE)
    if gh_match:
        github = gh_match.group(0)

    # 4. Extract experience years
    exp_years = 0.0
    exp_matches = re.findall(r"(\d+(\.\d+)?)\s*(\+)?\s*years?", text, re.IGNORECASE)
    if exp_matches:
        # Find maximum value to be safe, or just use the first match
        try:
            exp_years = float(exp_matches[0][0])
        except ValueError:
            exp_years = 2.0
    else:
        exp_years = 1.0

    # 5. Extract Skills (Keyword checking)
    skills = []
    skill_keywords = [
        "python", "java", "spring boot", "spring", "javascript", "typescript", "react", "angular", "vue",
        "kubernetes", "docker", "k8s", "aws", "gcp", "azure", "sql", "postgresql", "mysql", "redis",
        "mongodb", "fastapi", "flask", "django", "html", "css", "git", "ci/cd", "rest api", "graphql"
    ]
    text_lower = text.lower()
    for skill in skill_keywords:
        if re.search(r"\b" + re.escape(skill) + r"\b", text_lower):
            skills.append(skill.title())

    # 6. Education keywords
    education = []
    edu_keywords = ["university", "college", "institute", "bachelor", "master", "phd", "b.sc", "b.tech", "m.tech", "m.sc"]
    for line in lines:
        line_lower = line.lower()
        if any(keyword in line_lower for keyword in edu_keywords):
            if len(line) < 120:  # Avoid matching giant paragraphs
                education.append(line)

    summary = f"Local regex fallback parsed candidate with {exp_years} years of experience. Key skills include: {', '.join(skills[:5])}."

    return CandidateProfile(
        candidate_id=candidate_id,
        name=name,
        email=email,
        phone=phone,
        location="Unknown",
        linkedin=linkedin,
        github=github,
        summary=summary,
        skills=skills,
        experience_years=exp_years,
        companies=[],
        education=education,
        projects=[],
        certifications=[],
        current_company=None,
        current_title=None,
        notice_period_days=None,
        current_ctc=None,
        expected_ctc=None,
        confidence_score=0.40  # Lower confidence score for fallback
    )
