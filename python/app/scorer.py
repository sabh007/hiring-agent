import os
import re
from typing import Dict, Any, List, Tuple
import numpy as np
from python.app.config import load_system_config
from python.app.schemas import CandidateProfile
from python.app.embedder import get_or_create_candidate_embedding, get_or_create_jd_embedding

# Skill synonym normalization dictionary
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

def normalize_skill(skill: str) -> str:
    cleaned = skill.strip().lower()
    return SKILL_SYNONYMS.get(cleaned, cleaned)

def parse_job_description(jd_text: str) -> Dict[str, Any]:
    """
    Parses structural metadata headers from the JD text file, e.g.:
    Title: Backend Engineer
    Min Experience: 5
    Mandatory Skills: Java, Spring Boot, SQL
    Domain: Finance
    Education: Bachelor
    Description: We are looking for...
    """
    jd_metadata = {
        "title": "Job Role",
        "min_experience": 0.0,
        "mandatory_skills": [],
        "domain": "Generic",
        "education": "None",
        "raw_description": jd_text
    }

    lines = jd_text.split("\n")
    description_start = 0

    for i, line in enumerate(lines):
        if ":" in line:
            parts = line.split(":", 1)
            key = parts[0].strip().lower()
            val = parts[1].strip()

            if key in ["title", "role"]:
                jd_metadata["title"] = val
            elif key in ["min experience", "experience", "min_experience"]:
                try:
                    # extract numbers
                    match = re.search(r"(\d+(\.\d+)?)", val)
                    if match:
                        jd_metadata["min_experience"] = float(match.group(1))
                except ValueError:
                    pass
            elif key in ["mandatory skills", "mandatory_skills", "skills"]:
                jd_metadata["mandatory_skills"] = [normalize_skill(s) for s in val.split(",") if s.strip()]
            elif key in ["domain", "industry"]:
                jd_metadata["domain"] = val
            elif key in ["education", "degree"]:
                jd_metadata["education"] = val
        else:
            # If no colon and not empty, we assume description has started
            if line.strip():
                description_start = i
                break

    # Extract raw description text
    jd_metadata["raw_description"] = "\n".join(lines[description_start:]).strip()
    return jd_metadata

def evaluate_degree_level(education_list: List[str]) -> int:
    max_level = 0
    for edu in education_list:
        edu_lower = edu.lower()
        for deg, level in DEGREE_HIERARCHY.items():
            if re.search(r"\b" + re.escape(deg) + r"\b", edu_lower):
                if level > max_level:
                    max_level = level
    return max_level

def calculate_score(candidate: CandidateProfile, jd_metadata: Dict[str, Any], candidate_text: str) -> Dict[str, Any]:
    config = load_system_config()
    weights = config.get("scoring_weights", {
        "mandatory_skill_match": 40,
        "semantic_similarity": 25,
        "experience_match": 20,
        "domain_relevance": 10,
        "education_match": 5
    })

    # Normalized Candidate Skills
    cand_normalized_skills = {normalize_skill(s) for s in candidate.skills}
    jd_mandatory = jd_metadata["mandatory_skills"]

    # -------------------------------------------------------------
    # STAGE 1: HARD FILTERS
    # -------------------------------------------------------------
    rejections = []
    
    # 1. Experience filter
    cand_exp = candidate.experience_years if candidate.experience_years is not None else 0.0
    req_exp = jd_metadata["min_experience"]
    if cand_exp < req_exp:
        rejections.append(f"Experience unmet (required: {req_exp} years, candidate has: {cand_exp} years)")

    # 2. Mandatory skills filter
    missing_mandatory = []
    for skill in jd_mandatory:
        if skill not in cand_normalized_skills:
            missing_mandatory.append(skill)
    
    if missing_mandatory:
        rejections.append(f"Missing mandatory skills: {', '.join(missing_mandatory)}")

    # Check for stage 1 rejection
    if rejections:
        return {
            "status": "rejected",
            "rejections": rejections,
            "overall_score": 0.0,
            "stage_scores": {
                "mandatory_skill_match": 0.0,
                "semantic_similarity": 0.0,
                "experience_match": 0.0,
                "domain_relevance": 0.0,
                "education_match": 0.0
            },
            "warnings": [],
            "strengths": [],
            "weaknesses": rejections,
            "missing_skills": missing_mandatory
        }

    # -------------------------------------------------------------
    # STAGE 2: SEMANTIC SIMILARITY
    # -------------------------------------------------------------
    # Generate embeddings dynamically (using lazy loaded sentence-transformers)
    cand_emb = get_or_create_candidate_embedding(candidate.candidate_id, candidate.summary + " " + " ".join(candidate.skills))
    jd_emb = get_or_create_jd_embedding(jd_metadata["title"].replace(" ", "_").lower(), jd_metadata["raw_description"])

    # Dot product since vectors are normalized (equivalent to Cosine Similarity)
    semantic_score = float(np.dot(cand_emb, jd_emb))
    # Bound cosine similarity to [0.0, 1.0] range
    semantic_score = max(0.0, min(1.0, semantic_score))

    # -------------------------------------------------------------
    # STAGE 3: DEEP AGENT EVALUATION
    # -------------------------------------------------------------
    
    agent_result = get_deep_agent_score(candidate, jd_metadata, candidate_text)

    # Calculate overall weighted score out of 100
    w_skills = weights.get("mandatory_skill_match", 40)
    w_semantic = weights.get("semantic_similarity", 25)
    w_experience = weights.get("experience_match", 20)
    w_domain = weights.get("domain_relevance", 10)
    w_edu = weights.get("education_match", 5)

    weighted_total = agent_result["score"]

    # Compute strengths and weaknesses for recruiter insight
    strengths = agent_result.get("strengths", [])
    weaknesses = agent_result.get("weaknesses", [])
    warnings = agent_result.get("warnings", [])

    return {
        "status": "matched",
        "rejections": [],
        "overall_score": round(weighted_total, 2),
        "stage_scores": agent_result.get("stage_scores", {
            "mandatory_skill_match": 0.0,
            "semantic_similarity": round(semantic_score * 100, 2),
            "experience_match": 0.0,
            "domain_relevance": 0.0,
            "education_match": 0.0
        }),
        "warnings": warnings,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "missing_skills": []
    }
