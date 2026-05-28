# deep_agent_harness.py
"""Utility to create a LangChain DeepAgent for recruiter scoring.
It loads configuration from `config.py`, builds a system prompt, and returns an agent.
"""

from deepagents import create_deep_agent
from langchain_openai import ChatOpenAI
from python.app.config import load_system_config

def _build_system_prompt() -> str:
    """Construct the system prompt for the recruiter analysis agent.
    Includes the hiring manager requirement.
    """
    base_prompt = (
        "You are an expert recruiter AI. Analyze the candidate against the job description. "
        "Hiring manager wants to shortlist candidates for interview based on the score."
    )
    return base_prompt

def get_scoring_agent():
    """Create and return a DeepAgent ready for invocation.
    Currently no custom tools are added; the architecture allows adding them later.
    """
    cfg = load_system_config()
    model_name = cfg.get("llm_model", "google/gemma-4-E4B-it")
    temperature = cfg.get("llm_temperature", 0.1)
    # Use a LangChain OpenAI compatible chat model wrapper
    model = ChatOpenAI(model=model_name, temperature=temperature)
    system_prompt = _build_system_prompt()
    # No custom tools for now; placeholder list for future extension
    agent = create_deep_agent(
        model=model,
        system_prompt=system_prompt,
        tools=[],
        # default in‑memory filesystem is used
    )
    return agent
