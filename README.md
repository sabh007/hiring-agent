# AI Resume Shortlisting System

A production-quality, high-performance, and modular local AI-powered Resume Shortlisting System running completely on Windows laptops. This system processes resumes from a POP3 inbox (or local files dropped in `data/inbox`), standardizes extracted text, uses local PaddleOCR for scanned PDFs, performs local vLLM AI extraction (Gemma 2 4B), generates local embeddings (BAAI/bge-small-en-v1.5), runs a 3-Stage Scoring Pipeline, and renders interactive glassmorphic recruiter HTML dashboards.

---

## High-Level Architecture

The system utilizes a decoupled microservices architecture with local storage for low memory footprint and high inspectability.

```
                  +--------------------------------+
                  |       POP3 Email Server        |
                  +---------------+----------------+
                                  |
                                  v [Poll attachment / unzip]
+---------------------------------+--------------------------------+
|                   Java Spring Boot Ingestion Service             |
|                                                                  |
|   1. Duplicate check (fingerprint processed_emails.json)        |
|   2. PDF / DOC / DOCX Parsing (Apache PDFBox / Apache POI)       |
|   3. Standardize & clean raw text                                |
|   4. Low-Quality heuristic -> Trigger Python PaddleOCR Fallback   |
|   5. Forward cleaned raw_text to Python AI Service API           |
+---------------------------------+--------------------------------+
                                  |
                                  v [HTTP POST /candidates/process]
+---------------------------------+--------------------------------+
|                        Python FastAPI AI Service                 |
|                                                                  |
|   1. Local LLM Gemma 2 4B -> Extract Structured Candidate JSON   |
|   2. Local BAAI/bge-small-en-v1.5 -> Candidate & JD Embeddings   |
|   3. 3-Stage Score Engine (Hard Filters, Cosine, Weights)        |
|   4. Jinja2 Compiler -> Interactive recruiter HTML Dashboard     |
|   5. Expose REST APIs for visual candidate inspection            |
+------------------------------------------------------------------+
```

---

## Directory Structure Layout

The system uses a clean local filesystem for persistent storage.

```
hiring-agent/
├── build.gradle            # Gradle build configuration
├── settings.gradle         # Gradle settings
├── run_java.bat            # Windows runner for Java Ingestion service
├── src/                    # Spring Boot JDK 21 source codes
│   └── main/
│       ├── java/com/hiring/
│       │   ├── HiringAgentApplication.java   # App bootstrap & folder initializer
│       │   ├── config/SystemConfig.java      # Dynamic configuration loader
│       │   ├── model/                        # Duplicate fingerprints & signals
│       │   ├── service/                      # Ingestion, Parsers, and clients
│       │   └── scheduler/IngestionScheduler.java # Loop scheduler (Virtual Threads)
│       └── resources/application.yml         # Spring configuration
├── python/                 # Python AI Service
│   ├── app/
│   │   ├── main.py         # FastAPI endpoints and orchestration
│   │   ├── config.py       # JSON configuration reloader
│   │   ├── ocr.py          # PaddleOCR fallback module
│   │   ├── extractor.py    # OpenAI client with Regex-based recovery
│   │   ├── scorer.py       # 3-Stage Scoring engine
│   │   ├── reporter.py     # Jinja2 recruiter HTML compiler
│   │   └── schemas.py      # Pydantic schemas
│   ├── templates/
│   │   └── report_template.html # Glassmorphism recruiter dashboard
│   ├── requirements.txt    # Python requirements list
│   └── run_python.bat      # Windows virtual-env setup & FastAPI runner
└── data/                   # PERSISTENT LOCAL FILESYSTEM STORAGE
    ├── inbox/              # Drop raw resumes / ZIP files here to test!
    ├── resumes/            # Clean copies renamed as cand_xxxx.ext
    ├── parsed/             # Structured JSON candidate profiles
    ├── raw_text/           # Standardized raw text
    ├── embeddings/         # Local NumPy binary embeddings (.npy)
    ├── scores/             # Matching score metrics per JD
    ├── reports/            # Compiled recruiter HTML reports
    ├── jds/                # Job descriptions txt files
    ├── processed/          # Email fingerprint processed_emails.json
    ├── logs/               # Application execution log files
    └── config/             # System configuration system_config.json
```

---

## Windows Setup Instructions & Installation

### Prerequisites
1. **Java JDK 21**: Make sure JDK 21 is installed and `java` is in your environment PATH variables.
2. **Python 3.10+**: Make sure Python is installed and `python` is in your environment PATH variables.
3. **vLLM / Inference Server**: Ensure you have a local OpenAI-Compatible inference server running on port `8000`.
   - If using Ollama: `ollama run gemma2:4b` (port `11434` or mapped, update `system_config.json` accordingly).
   - If using vLLM: `vllm serve google/gemma-2-4b-it --port 8000`.
   - If using LM Studio: Start local server on port `8000` with Gemma 2 4B loaded.

### Step 1: Clone/Extract Workspace
Set this repository in your local folder: `c:\Users\sabh0\Desktop\workspace\hiring agent`.

### Step 2: Configure System Settings
Edit `data/config/system_config.json` to change weights, LLM base URL, models, or supply POP3 inbox credentials:
```json
{
  "vllm_base_url": "http://localhost:8000/v1",
  "llm_model": "google/gemma-2-4b-it",
  "embedding_model": "BAAI/bge-small-en-v1.5",
  "llm_temperature": 0.1,
  "pop3_poll_interval_ms": 10000
}
```
*Note: If no POP3 inbox is configured, the system gracefully bypasses email fetching and operates in "Local Ingest" mode, automatically checking `data/inbox` for dropped resumes!*

### Step 3: Run the Python AI Service
Double-click or run from command prompt:
```bash
c:\Users\sabh0\Desktop\workspace\hiring agent\python\run_python.bat
```
This batch script will:
1. Create a local virtual environment (`.venv`).
2. Activate it.
3. Install/upgrade pip and run `pip install -r requirements.txt`.
4. Start the FastAPI server on `http://localhost:8082` with hot reloading enabled.

### Step 4: Run the Java Ingestion Service
Open a second command prompt/powershell and run:
```bash
c:\Users\sabh0\Desktop\workspace\hiring agent\run_java.bat
```
This will compile the Java Spring Boot service and start a background thread polling `data/inbox` every 10 seconds.

---

## End-to-End Execution Flow

1. **Job Placement**: Drop job description text files inside `data/jds/` (e.g. the pre-populated `backend_engineer.txt`).
2. **Resume Dropping**: Copy resume files (PDF, DOCX, DOC, or TXT) inside `data/inbox/` (we pre-populated `candidate_alice.txt` and `candidate_bob.txt`).
3. **Ingestion Loop**:
   - The Java Service detects these files.
   - It performs duplicate checking and renames them to `cand_0001.txt`, `cand_0002.txt` under `data/resumes/`.
   - It cleans and extracts raw text, saving it under `data/raw_text/`.
   - If a PDF lacks readable text, it triggers `PaddleOCR` Fallback via Python service.
   - It posts the parsed candidate text to the Python API endpoint `/candidates/process`.
4. **AI Processing**:
   - The Python AI Service runs Gemma 2 4B to extract structured details, saving it as `data/parsed/cand_xxxx.json`.
   - It computes BAAI embeddings and Cosine Similarity.
   - It runs the 3-Stage scoring engine (Experience checks, skill mappings, weights).
   - It compiles a beautiful interactive `latest.html` report under `data/reports/`.
5. **Recruiter Inspection**: Open your browser and go to `http://localhost:8082/reports/latest` to access the Recruiter Dashboard!

---

## 3-Stage Scoring Pipeline

The scoring logic is deterministic, inspectable, and completely configurable:

```
+-----------------------------------------------------------------+
| STAGE 1: HARD FILTERS                                           |
| Excludes candidate immediately (Score = 0%) if:                  |
| - Candidate Exp < JD Min Exp                                    |
| - Candidate is missing critical mandatory skills                |
+-------------------------------+---------------------------------+
                                | Pass
                                v
+-----------------------------------------------------------------+
| STAGE 2: SEMANTIC SIMILARITY                                    |
| Computes Cosine Similarity between Candidate Summary + Skills    |
| and the Job Description using BAAI/bge-small-en-v1.5.           |
+-------------------------------+---------------------------------+
                                | Compute Metrics
                                v
+-----------------------------------------------------------------+
| STAGE 3: WEIGHTED MATCHING                                      |
| Combines sub-scores:                                            |
| - Mandatory Skill Match: 40% (% of mandatory skills possessed)   |
| - Semantic Cosine Similarity: 25%                              |
| - Experience Range Match: 20%                                   |
| - Domain Relevance Check: 10% (Keyword domain alignment)        |
| - Education Match Check: 5% (Degree hierarchy match)           |
+-------------------------------+---------------------------------+
                                | Maximize Insight
                                v
                Interactive compatibility report generated!
```

### Experience Range-Based Matching
Avoids naive sorting (e.g. matching an 18-year senior engineer for a junior dev job):
- If `Candidate Exp` is within `[JD Min, JD Min + 4]` -> Full `1.0` Experience score.
- If `Candidate Exp` is senior by `5-9` years -> `0.85` score + "Moderately Overqualified" warnings.
- If `Candidate Exp` is senior by `>= 10` years -> `0.70` score + "Massively Overqualified" warning flags.

---

## Example Outputs

### 1. Structured Candidate Profile (`data/parsed/cand_0001.json`)
```json
{
  "candidate_id": "cand_0001",
  "name": "Alice Vance",
  "email": "alice.vance@email.com",
  "phone": "+1-555-0199",
  "location": "Chicago, IL",
  "linkedin": "https://linkedin.com/in/alicevance",
  "github": "https://github.com/alicev",
  "summary": "Highly motivated Senior Backend Developer with 5 years of experience building scalable web applications. Expert in Java systems, Spring Boot, and PostgreSQL.",
  "skills": ["Java", "Spring Boot", "SQL", "REST API", "Docker", "Kubernetes", "AWS", "Python"],
  "experience_years": 5.0,
  "companies": ["E-Commerce Corp", "DevSolutions LLC"],
  "education": ["Bachelor of Science in Computer Science - University of Illinois"],
  "projects": ["REST APIs microservices migration"],
  "certifications": [],
  "current_company": "E-Commerce Corp",
  "current_title": "Lead Backend Engineer",
  "notice_period_days": 30,
  "current_ctc": null,
  "expected_ctc": null,
  "confidence_score": 0.95
}
```

### 2. Match Scores Result (`data/scores/cand_0001_backend_engineer.json`)
```json
{
  "status": "matched",
  "rejections": [],
  "overall_score": 96.25,
  "stage_scores": {
    "mandatory_skill_match": 100.0,
    "semantic_similarity": 85.0,
    "experience_match": 100.0,
    "domain_relevance": 100.0,
    "education_match": 100.0
  },
  "warnings": [],
  "strengths": [
    "Matches all critical mandatory skills.",
    "Strong semantic/conceptual fit for the description.",
    "Optimal professional experience range.",
    "Demonstrates prior experience in the requested domain (E-commerce).",
    "Meets or exceeds minimum educational requirements."
  ],
  "weaknesses": [],
  "missing_skills": []
}
```

---

## Strategy Details

### Threading Strategy
- **Java Ingest**: Uses Spring Boot virtual threads (`spring.threads.virtual.enabled: true`) via a bounded Per-Task Executor (`Executors.newVirtualThreadPerTaskExecutor()`). This ensures high-throughput file copying, ZIP extraction, and API POST calls without blocking OS threads or bottlenecking a Windows host CPU.
- **Python Inference**: Employs single-threaded request queues for the LLM to prevent vLLM server overloading. This bounds maximum concurrency (config `max_parallel_llm_requests`) to respect laptop GPU/RAM boundaries.

### Logging Strategy
- **Java Service**: Outputs structured, timestamped logs using Logback to `data/logs/java_application.log`.
- **Python Service**: Integrates FastAPI standard logs directly visible on uvicorn CLI to inspect extractions.
- **Inspectability**: Recruiter-friendly raw files, matched score metrics, and parsed JSON profiles are persisted and can be viewed directly under `data/`.

### Retry and Recovery Strategy
- **Ingestion Resiliency**: Pipeline never crashes. If a PDF is corrupted, or Java text extraction crashes, it falls back to PaddleOCR. If OCR fails, the file is logged and moved to processed folder with an error warning.
- **LLM Recovery**: If Gemma outputs malformed JSON, a regex handler extracts bracket segments `{ ... }`. If that fails, a 2-attempt retry is made. If the local LLM goes completely offline, a deterministic regex parser takes over to complete the candidate profile structure so the system continues operating smoothly.
