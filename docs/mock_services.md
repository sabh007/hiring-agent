# Mock Services Guide

## Purpose
This document describes how to run the **Hiring Agent** project in a completely mocked mode. It replaces external dependencies (LLM, OCR, POP3 email) with deterministic, offline stubs so you can run end‑to‑end tests on any machine (including CI) without a GPU or network access.

## 1️⃣ Mock LLM (DeepAgent) – Python
The DeepAgent is wrapped by `python/app/deep_agent_harness.py`. For testing we replace the real model with a simple function that returns a static JSON payload.

### Implementation
Create a file `python/app/mock_deep_agent.py` with:
```python
import json
from deepagents import create_deep_agent

def mock_score_agent():
    # Returns a DeepAgent whose invoke method returns a fixed response
    def invoke(_):
        return {
            "score": 92,
            "strengths": ["Matches all mandatory skills", "Strong domain relevance"],
            "weaknesses": [],
            "warnings": [],
            "stage_scores": {
                "mandatory_skill_match": 100,
                "semantic_similarity": 85,
                "experience_match": 100,
                "domain_relevance": 100,
                "education_match": 100,
            },
        }
    return type("MockAgent", (), {"invoke": staticmethod(invoke)})()
```
Then edit `deep_agent_harness.py` (or set an env var) to import `mock_score_agent` instead of the real `ChatOpenAI` model when `MOCK=true`.

## 2️⃣ Mock OCR – Python
If a PDF needs OCR, the real `ocr.py` calls PaddleOCR. For tests replace it with a stub that simply copies the raw PDF text to the output directory. Create `python/app/mock_ocr.py`:
```python
import shutil

def fallback_ocr(input_path: str, output_path: str):
    # No actual OCR – just copy the file contents
    shutil.copyfile(input_path, output_path)
```
Configure the FastAPI route to use this stub when `MOCK=true`.

## 3️⃣ Mock POP3 / Ingestion – Java
The Java service reads from a POP3 server. For a mock run you can disable the POP3 client and make the scheduler poll the local `data/inbox/` directory only.

### Steps
1. In `src/main/resources/application.yml` add a profile `mock`:
```yaml
spring:
  profiles: mock
app:
  pop3:
    enabled: false
  ingestion:
    mode: local   # forces directory polling only
```
2. Start the Java service with the profile:
```bash
java -jar hiring-agent.jar --spring.profiles.active=mock
```
The service will now skip network calls and just process files placed in `data/inbox/`.

## 4️⃣ End‑to‑End Mock Script
Create a shell (or batch) script `docs/run_mock_end_to_end.sh` (or `run_mock_end_to_end.bat` for Windows) that:
```bash
#!/usr/bin/env bash
# 1. Start mock FastAPI server
export MOCK=true
python -m uvicorn python.app.main:app --port 8082 &
FASTAPI_PID=$!

# 2. Start Java service in mock profile
java -jar java/build/libs/hiring-agent.jar --spring.profiles.active=mock &
JAVA_PID=$!

# 3. Populate mock data
cp data/mock/sample_resume.pdf data/inbox/
cp data/mock/sample_jd.txt data/jds/

# 4. Wait for processing (simple poll)
sleep 10

# 5. Open the generated report (Windows)
start http://localhost:8082/reports/latest

# 6. Clean up
kill $FASTAPI_PID $JAVA_PID
```
**Note:** Adjust paths for your Windows environment (`start` works in CMD/PowerShell).

## 5️⃣ Running the Tests
The repository already contains a pytest file `python/app/test_deep_agent.py` that uses the mock agent. Run:
```bash
python -m pytest python/app/test_deep_agent.py
```
It should pass without contacting any external LLM.

---

By following this guide you can execute the full ingestion‑scoring‑reporting pipeline locally, deterministically, and without any external services. When you are ready for production, simply unset `MOCK` and restore the original configuration.
