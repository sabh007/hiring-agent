import unittest
from unittest.mock import patch

from python.app.deep_agent import get_deep_agent_score
from python.app.schemas import CandidateProfile

# Minimal mock CandidateProfile (assuming dataclass with fields used)
class MockCandidate(CandidateProfile):
    def __init__(self):
        self.candidate_id = "cand123"
        self.name = "John Doe"
        self.summary = "Experienced software engineer with Python and Java."
        self.skills = ["Python", "Java"]
        self.experience_years = 5
        self.education = ["Bachelor of Science"]

# Mock agent that returns a simple dict
class MockAgent:
    def invoke(self, payload):
        return {
            "score": 85,
            "strengths": ["Strong Python skill"],
            "weaknesses": ["Limited Java experience"],
            "warnings": [],
            "stage_scores": {
                "mandatory_skill_match": 80,
                "semantic_similarity": 75,
                "experience_match": 90,
                "domain_relevance": 85,
                "education_match": 100
            }
        }

class TestDeepAgent(unittest.TestCase):
    @patch("python.app.deep_agent_harness.get_scoring_agent")
    def test_get_deep_agent_score(self, mock_get_agent):
        mock_get_agent.return_value = MockAgent()
        cand = MockCandidate()
        jd_meta = {
            "mandatory_skills": ["python", "java"],
            "min_experience": 3,
            "domain": "software",
            "education": "bachelor"
        }
        result = get_deep_agent_score(cand, jd_meta, cand.summary)
        self.assertIn("score", result)
        self.assertEqual(result["score"], 85)
        self.assertIn("strengths", result)
        self.assertIsInstance(result["strengths"], list)
        self.assertIn("stage_scores", result)
        self.assertEqual(result["stage_scores"]["mandatory_skill_match"], 80)

if __name__ == "__main__":
    unittest.main()
