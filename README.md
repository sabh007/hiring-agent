# AI Resume Shortlisting System

A modular, production‑quality local AI‑powered Resume Shortlisting System for Windows execution. This system processes resumes from a POP3 inbox, extracts raw text, performs layout-aware OCR fallback using PaddleOCR, generates structured candidate profiles using a local **LangChain DeepAgent**, runs a deterministic 3-stage compatibility scoring engine, compiles interactive recruiter HTML dashboards, and transmits daily shortlist summary reports via SMTP.

---

## 📦 High-Level Architecture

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
|   2. PDF / DOC / DOCX Ingestion (Apache PDFBox / Apache POI)     |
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
|   5. SMTP Notifier -> Transmit summary email with rankings        |
|   6. Expose REST APIs for visual candidate inspection            |
+------------------------------------------------------------------+
```

---

## 🛠️ Prerequisites
1. **Java JDK 21**: Verify that `java` is configured in your environment PATH.
2. **Python 3.10+**: Verify that `python` is configured in your environment PATH.
3. **Local LLM Server**: Start a local OpenAI-Compatible inference server on port `8000`.
   - vLLM option: `vllm serve google/gemma-2-4b-it --port 8000`
   - Ollama option: `ollama run gemma2:4b` (ensure port is mapped and update `system_config.json`).
4. **Git**: Optional (for codebase cloning).

---

## ⚙️ Configuration Reference (`data/config/system_config.json`)

All runtime options are managed in a single, dynamically reloaded config file at `data/config/system_config.json`.

| Property | Type | Default Value | Description |
|:---|:---|:---|:---|
| `vllm_base_url` | String | `"http://localhost:8000/v1"` | Port address of your local LLM engine. |
| `llm_model` | String | `"google/gemma-2-4b-it"` | Name of the vLLM model to query. |
| `embedding_model` | String | `"BAAI/bge-small-en-v1.5"` | Local model used for vector generation. |
| `llm_temperature` | Float | `0.1` | Controls generation temperature. |
| `llm_max_tokens` | Integer | `2048` | Max completion bounds. |
| `max_parallel_llm_requests` | Integer | `2` | Bounded executor capacity to prevent GPU overload. |
| `ocr_enabled` | Boolean | `true` | Enables local PaddleOCR when text extraction yields poor quality. |
| `use_mock_agent` | Boolean | `false` | When true, runs Python scorer in offline mock mode (no GPU needed). |
| `mock_ingest` | Boolean | `false` | When true, runs Java ingestion in offline mock mode. |
| **Email Source (POP3)** | | | |
| `pop3_enabled` | Boolean | `true` | Enables POP3 email mailbox polling. |
| `pop3_host` | String | `"pop.example.com"` | POP3 server address containing incoming resumes. |
| `pop3_port` | Integer | `995` | Secure POP3 port. |
| `pop3_ssl` | Boolean | `true` | Use secure socket connections for email polling. |
| `pop3_username` | String | `"recruiter@example.com"` | **Whose email account receives resumes**: System polls this box for attachments. |
| `pop3_password` | String | `"password"` | Secure password/auth token for POP3. |
| `pop3_poll_interval_ms` | Integer | `60000` | Ingestion cycle delay interval. |
| **Email Summary (SMTP)** | | | |
| `smtp_enabled` | Boolean | `false` | Enable daily shortlisting summary emails. |
| `smtp_host` | String | `"smtp.example.com"` | Outbound SMTP mail server. |
| `smtp_port` | Integer | `587` | Outbound secure SMTP port (TLS/SSL). |
| `smtp_ssl` | Boolean | `true` | Connect to SMTP using SSL wrapper. |
| `smtp_username` | String | `"recruiter@example.com"` | Outbound email auth account name. |
| `smtp_password` | String | `"password"` | Outbound email auth account password. |
| `smtp_from` | String | `"recruiter@example.com"` | Outbound sender email address. |
| `smtp_to` | String | `"hiring.manager@example.com"` | **To Whom the daily summary gets sent**: Recipient recruiter/manager. |
| **3-Stage Scoring Weights** | | | |
| `scoring_weights.mandatory_skill_match` | Integer | `40` | Percentage weight of mandatory skills match. |
| `scoring_weights.semantic_similarity` | Integer | `25` | Percentage weight of dense embedding match. |
| `scoring_weights.experience_match` | Integer | `20` | Percentage weight of range-based experience match. |
| `scoring_weights.domain_relevance` | Integer | `10` | Percentage weight of domain keyword frequency. |
| `scoring_weights.education_match` | Integer | `5` | Percentage weight of educational hierarchy level. |

---

## 📬 Email Workflows & Routing Details

The system manages two distinct email pipelines:

1. **Incoming Resumes Ingestion (POP3)**
   - **Source Account**: Configured via `pop3_username` (e.g., `recruiter@example.com`).
   - **Flow**: Candidates send emails containing their resume attachments directly to this account. The Java Ingestion Service polls this mailbox, downloads PDF/DOCX/DOC attachments, verifies the contents against resume heuristic checks, calculates content hashes, and stores duplicate fingerprint keys inside `data/processed/processed_emails.json` to prevent duplicate indexing.
   - **Local Inbox Drop**: If POP3 credentials are set to default placeholders, the Java Service operates in `"Local Ingest"` mode, scanning `data/inbox` for dropped resume files (PDF, DOCX, DOC, or TXT).

2. **Daily Shortlisting Summary Reports (SMTP)**
   - **Sender Account**: Configured via `smtp_from` / `smtp_username` (e.g., `recruiter@example.com`).
   - **Recipient Account**: Configured via `smtp_to` (e.g., `hiring.manager@example.com`). This represents the hiring manager or recruiter who reviews shortlist candidates.
   - **Flow**: Whenever new candidate shortlists are generated, the system creates a daily compiled HTML summary, lists top candidate rankings for each job opening (JD), lists their strengths and missing skills, logs the email output locally to `data/logs/email_summary_<date>.json` for complete inspectability, and transmits it along with the full attached recruiter dashboard HTML report to the recipient.

---

## 🚀 Execution Guide (Running All Services)

To run the full pipeline locally, follow these steps:

### 1. Start the Python FastAPI Service
From a command prompt, run:
```bash
python\run_python.bat
```
This batch script will:
- Establish a local virtual environment (`.venv`) if not present.
- Activate the virtual environment.
- Install or upgrade dependencies specified in `requirements.txt`.
- Start the FastAPI backend on `http://localhost:8082` with hot-reloading.

### 2. Start the Java Ingestion Service
From a second command prompt, run:
```bash
java\run_java.bat
```
This compiles the Spring Boot project using Gradle and runs the background scheduler, polling POP3 or checking the local drop folder `data/inbox` every 60 seconds (or your configured interval).

---

## 🧪 Testing Guide (Verifying All Services)

Both the Java and Python codebases contain self-contained unit and integration test suites that can be executed offline.

### 1. Java Ingestion & Fingerprint Test
Verify duplicate checking and Jakarta Mail integrations by running JUnit tests:
```bash
.\gradlew.bat test
```
The test results and coverage data will compile locally under `build/reports/tests/test/index.html`.

### 2. Python Scorer & DeepAgent Wrapper Test
Verify that the LangChain DeepAgent wrapper compiles and maps schemas correctly without needing a real LLM:
```bash
# Make sure virtual environment is activated
python\.venv\Scripts\activate.bat
python -m unittest python/app/test_deep_agent.py
```

### 3. End-to-End Mock Ingestion Cycle
For completely deterministic offline testing without hitting POP3 or local LLMs:
1. Open `data/config/system_config.json` and adjust:
   ```json
   "use_mock_agent": true,
   "mock_ingest": true
   ```
2. Start the mock FastAPI server:
   ```bash
   python\run_python.bat
   ```
3. Run the mock Java pipeline:
   ```bash
   java\run_java.bat --mock
   ```
4. Access `http://localhost:8082/reports/latest` to inspect the generated dashboard featuring mock candidates Alice Vance and Bob Vance.

---

## 📊 Viewing the UI Dashboard Reports
Recruiters and hiring managers can visually inspect all active candidates, jobs, compatibility scores, and narrative strengths/weaknesses directly through the web UI:
- Open your browser and navigate to: `http://localhost:8082/reports/latest`
- To fetch structured raw profiles, call: `GET http://localhost:8082/candidates`
- To download a candidate's original resume file: `GET http://localhost:8082/candidates/{id}/resume`
- To inspect specific match scores: `GET http://localhost:8082/scores`

---

## 🤖 LangChain DeepAgent Design Pattern Compliance
- **Factory Harness (`deep_agent_harness.py`)**: Reusable model instantiation utilizing a local `ChatOpenAI` configuration.
- **No Direct LLM Bindings**: `deep_agent.py` acts as a pure function wrapper. It isolates LLM completion logic from general scoring pipelines.
- **Robust Outbound Sanitization**: Implements custom regex bounds parsing if the model generates loose JSON output, falling back to computed base metrics to ensure the shortlisting service remains online.
