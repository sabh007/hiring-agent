import json
import re
from typing import Any

from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage, SystemMessage

from python.app.schemas import CandidateProfile
from python.app.config import load_system_config


def _clean_response(content: str) -> str:
    """Remove markdown code fences and extract the JSON block."""
    if "```json" in content:
        content = content.split("```json")[1].split("```")[0].strip()
    elif "```" in content:
        content = content.split("```")[1].split("```")[0].strip()
    # Find first JSON object
    match = re.search(r"\{.*\}", content, re.DOTALL)
    if match:
        return match.group(0)
    return content


def parse_candidate_profile(raw_text: str, candidate_id: str) -> CandidateProfile:
    """Parse a resume using LangChain + local vLLM.

    Args:
        raw_text: The extracted resume text.
        candidate_id: Unique identifier for the candidate.

    Returns:
        CandidateProfile instance constructed from the LLM output.
    """
    config = load_system_config()
    llm = ChatOpenAI(
        model=config.get("llm_model", "google/gemma-4-E4B-it"),
        temperature=config.get("llm_temperature", 0.1),
        max_tokens=config.get("llm_max_tokens", 2048),
        base_url=config.get("vllm_base_url", "http://localhost:8000/v1"),
        api_key="dummy"
    )

    system_msg = SystemMessage(content="You are a precise resume parser. Output ONLY a valid JSON object matching the provided schema. Do not include any markdown or extra text.")
    prompt = f"""You are a professional recruiter assistant. Your task is to analyze the following resume and extract a candidate profile as a JSON object.

Target JSON Schema (fill values, keep candidate_id as provided):
{{
  \"candidate_id\": \"{candidate_id}\",
  \"name\": \"\",
  \"email\": \"\",
  \"phone\": \"\",
  \"location\": \"\",
  \"linkedin\": \"\",
  \"github\": \"\",
  \"summary\": \"\",
  \"skills\": [],
  \"experience_years\": null,
  \"companies\": [],
  \"education\": [],
  \"projects\": [],
  \"certifications\": [],
  \"current_company\": null,
  \"current_title\": null,
  \"notice_period_days\": null,
  \"current_ctc\": null,
  \"expected_ctc\": null,
  \"confidence_score\": 0.0
}}

Resume text to extract:
---
{raw_text}
---
"""
    human_msg = HumanMessage(content=prompt)

    try:
        response = llm([system_msg, human_msg])
        content = response.content.strip()
        json_str = _clean_response(content)
        data = json.loads(json_str)
        # Ensure candidate_id is correct and assign a default confidence if missing
        data["candidate_id"] = candidate_id
        if "confidence_score" not in data or data["confidence_score"] == 0.0:
            data["confidence_score"] = 0.90
        return CandidateProfile(**data)
    except Exception as e:
        # If the LLM call fails, fall back to deterministic regex extraction defined elsewhere.
        from python.app.extractor import run_regex_fallback_extraction
        print(f"LangChain extraction failed: {e}. Using regex fallback.")
        return run_regex_fallback_extraction(raw_text, candidate_id)
