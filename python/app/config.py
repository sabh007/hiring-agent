import json
import os
from typing import Dict, Any

CONFIG_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../data/config/system_config.json"))

def load_system_config() -> Dict[str, Any]:
    if not os.path.exists(CONFIG_PATH):
        return {
            "vllm_base_url": "http://localhost:8000/v1",
            "llm_model": "google/gemma-2-4b-it",
            "embedding_model": "BAAI/bge-small-en-v1.5",
            "llm_temperature": 0.1,
            "llm_max_tokens": 2048,
            "max_parallel_llm_requests": 2,
            "ocr_enabled": True,
            "scoring_weights": {
                "mandatory_skill_match": 40,
                "semantic_similarity": 25,
                "experience_match": 20,
                "domain_relevance": 10,
                "education_match": 5
            }
        }
    try:
        with open(CONFIG_PATH, 'r') as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading system config from {CONFIG_PATH}: {e}")
        # Return standard defaults
        return {
            "vllm_base_url": "http://localhost:8000/v1",
            "llm_model": "google/gemma-2-4b-it",
            "embedding_model": "BAAI/bge-small-en-v1.5",
            "llm_temperature": 0.1,
            "llm_max_tokens": 2048,
            "max_parallel_llm_requests": 2,
            "ocr_enabled": True,
            "scoring_weights": {
                "mandatory_skill_match": 40,
                "semantic_similarity": 25,
                "experience_match": 20,
                "domain_relevance": 10,
                "education_match": 5
            }
        }
