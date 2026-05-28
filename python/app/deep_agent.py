import json
import re
from typing import List, Dict, Any
# from openai import OpenAI  # Removed in favor of DeepAgent harness

from python.app.config import load_system_config
from python.app.schemas import CandidateProfile


def _calculate_stage_metrics(candidate: CandidateProfile, jd_metadata: Dict[str, Any], candidate_text: str) -> Dict[str, Any]:
    """Compute the basic stage‑3 metrics used for the final score.
    Returns skill_score, exp_score, domain_score, edu_score, warnings.
    """
    # Skills
    cand_normalized_skills = {normalize_skill(s) for s in candidate.skills}
    jd_mandatory = jd_metadata.get("mandatory_skills", [])
    skill_score = 1.0
    if jd_mandatory:
        matched = [s for s in jd_mandatory if s in cand_normalized_skills]
        skill_score = len(matched) / len(jd_mandatory)

    # Experience
    req_exp = jd_metadata.get("min_experience", 0.0)
    cand_exp = candidate.experience_years or 0.0
    warnings: List[str] = []
    exp_score = 1.0
    if cand_exp > req_exp + 9:
        exp_score = 0.70
        warnings.append(f"Overqualified: Candidate has {cand_exp} years, JD asks for {req_exp}.")
    elif cand_exp > req_exp + 4:
        exp_score = 0.85
        warnings.append(f"Moderately overqualified: {cand_exp} years vs {req_exp} required.")

    # Domain relevance
    domain = jd_metadata.get("domain", "generic").lower()
    domain_score = 0.0
    if domain != "generic":
        text_to_search = (candidate_text + " " + candidate.summary).lower()
        if domain in text_to_search:
            domain_score = 1.0
        else:
            sub_kws = [k.strip() for k in domain.split() if len(k.strip()) > 3]
            if sub_kws:
                matches = sum(1 for kw in sub_kws if kw in text_to_search)
                domain_score = min(1.0, (matches / len(sub_kws)) * 0.5)

    # Education
    edu_score = 1.0
    jd_edu_str = jd_metadata.get("education", "").lower()
    jd_edu_level = 0
    for deg, level in DEGREE_HIERARCHY.items():
        if deg in jd_edu_str:
            jd_edu_level = level
            break
    cand_edu_level = evaluate_degree_level(candidate.education)
    if jd_edu_level > 0:
        if cand_edu_level >= jd_edu_level:
            edu_score = 1.0
        elif cand_edu_level > 0:
            edu_score = 0.5
        else:
            edu_score = 0.0

    return {
        "skill_score": skill_score,
        "exp_score": exp_score,
        "domain_score": domain_score,
        "edu_score": edu_score,
        "warnings": warnings,
    }


def _build_prompt(candidate: CandidateProfile, jd_metadata: Dict[str, Any], metrics: Dict[str, Any]) -> str:
    """Create a detailed LLM prompt that asks for a narrative analysis.
    The prompt includes the resume text, JD, and the numeric metrics.
    """
    prompt = f"""
You are an expert recruiter AI. Analyze the following candidate against the job description and provide:
1. A short overall suitability score (0‑100).
2. A breakdown of the scores you already computed (skill match, semantic similarity, experience fit, domain relevance, education match).
3. Strengths – bullet points highlighting the candidate's biggest advantages.
4. Weaknesses – bullet points of gaps or concerns.
5. Any warnings or notable observations.

Candidate ID: {candidate.candidate_id}
Name: {candidate.name}
Resume excerpt (first 500 chars): {candidate.summary[:500]}
Skills: {', '.join(candidate.skills)}
Experience (years): {candidate.experience_years}
Education: {', '.join(candidate.education)}

Job Title: {jd_metadata.get('title', 'N/A')}
Job Mandatory Skills: {', '.join(jd_metadata.get('mandatory_skills', []))}
Minimum Experience: {jd_metadata.get('min_experience', 0)}
Domain: {jd_metadata.get('domain', 'generic')}
Education Requirement: {jd_metadata.get('education', 'None')}

Numeric metrics (already calculated):
- Skill match: {metrics['skill_score']:.2f}
- Experience match: {metrics['exp_score']:.2f}
- Domain relevance: {metrics['domain_score']:.2f}
- Education match: {metrics['edu_score']:.2f}

Please respond in JSON with the following keys exactly:
{{
  "score": <int 0‑100>,
  "strengths": [<strings>],
  "weaknesses": [<strings>],
  "warnings": [<strings>],
  "stage_scores": {{
    "mandatory_skill_match": <int>,
    "semantic_similarity": <int>,
    "experience_match": <int>,
    "domain_relevance": <int>,
    "education_match": <int>
  }}
}}
"""
    return prompt


def get_deep_agent_score(candidate: CandidateProfile, jd_metadata: Dict[str, Any], candidate_text: str) -> Dict[str, Any]:
    """Run the LangChain DeepAgent to produce a rich scoring result.
    Returns a dictionary compatible with the scorer's expectations.
    """
    # Compute numeric metrics
    metrics = _calculate_stage_metrics(candidate, jd_metadata, candidate_text)
    # Build the prompt
    prompt = _build_prompt(candidate, jd_metadata, metrics)
    # Get the DeepAgent instance
    from python.app.deep_agent_harness import get_scoring_agent
    agent = get_scoring_agent()
    # Invoke the agent with the prompt
    response = agent.invoke({"messages": [{"role": "user", "content": prompt}]})
    # The DeepAgent should return a dict directly (or JSON string). Normalize.
    if isinstance(response, str):
        try:
            data = json.loads(response)
        except json.JSONDecodeError:
            data = {}
    else:
        data = response if isinstance(response, dict) else {}
    # Ensure required keys, fall back to computed metrics if missing
    result: Dict[str, Any] = {
        "score": data.get("score", round((metrics['skill_score'] + metrics['exp_score'] + metrics['domain_score'] + metrics['edu_score']) / 4 * 100, 2)),
        "strengths": data.get("strengths", []),
        "weaknesses": data.get("weaknesses", []),
        "warnings": data.get("warnings", metrics.get("warnings", [])),
        "stage_scores": data.get("stage_scores", {
            "mandatory_skill_match": round(metrics['skill_score'] * 100, 2),
            "semantic_similarity": 0,
            "experience_match": round(metrics['exp_score'] * 100, 2),
            "domain_relevance": round(metrics['domain_score'] * 100, 2),
            "education_match": round(metrics['edu_score'] * 100, 2)
        })
    }
    return result

# Helper functions reused from scorer for normalization and degree evaluation

def normalize_skill(skill: str) -> str:
    cleaned = skill.strip().lower()
    return SKILL_SYNONYMS.get(cleaned, cleaned)

SKILL_SYNONYMS = {
    "k8s": "kubernetes",
    "kube": "kubernetes",
    "kubernetes": "kubernetes",
    "js": "javascript",
    "javascript": "javascript",
    "ts": "typescript",
    "typescript": "typescript",
    "spring": "spring boot",
    "springboot": "spring boot",
    "spring boot": "spring boot",
    "react": "react",
    "reactjs": "react",
    "react.js": "react",
    "aws": "amazon web services",
    "amazon web services": "amazon web services",
    "gcp": "google cloud platform",
    "google cloud": "google cloud platform",
    "google cloud platform": "google cloud platform",
    "docker": "docker",
    "container": "docker",
    "py": "python",
    "python": "python"
}

DEGREE_HIERARCHY = {
    "none": 0,
    "highschool": 1,
    "diploma": 1,
    "bachelor": 2,
    "b.sc": 2,
    "b.tech": 2,
    "ba": 2,
    "bs": 2,
    "master": 3,
    "m.sc": 3,
    "m.tech": 3,
    "ma": 3,
    "ms": 3,
    "mba": 3,
    "phd": 4,
    "doctorate": 4,
    "ph.d": 4
}

def evaluate_degree_level(education_list: List[str]) -> int:
    max_level = 0
    for edu in education_list:
        edu_lower = edu.lower()
        for deg, level in DEGREE_HIERARCHY.items():
            if re.search(r"\b" + re.escape(deg) + r"\b", edu_lower):
                if level > max_level:
                    max_level = level
    return max_level
