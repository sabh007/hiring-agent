import os
import glob
import json
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from typing import Dict, Any, List

from python.app.schemas import ProcessRequest, CandidateProfile
from python.app.extractor import extract_candidate_profile
from python.app.embedder import get_or_create_candidate_embedding
from python.app.ocr import extract_text_from_pdf_ocr
from python.app.reporter import generate_recruiter_report

app = FastAPI(title="AI Resume Shortlisting System - Python AI Service")

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../data"))

@app.post("/candidates/process")
async def process_candidate(request: ProcessRequest):
    cand_id = request.candidate_id
    raw_text_path = os.path.join(DATA_DIR, "raw_text", f"{cand_id}.txt")
    
    if not os.path.exists(raw_text_path):
        raise HTTPException(status_code=404, detail=f"Cleaned raw text file not found for {cand_id}")

    try:
        # 1. Read raw text
        with open(raw_text_path, "r", encoding="utf-8") as f:
            raw_text = f.read()

        # 2. Run LLM/Fallback extraction
        print(f"Triggering structured AI profile extraction for candidate: {cand_id}...")
        profile: CandidateProfile = extract_candidate_profile(raw_text, cand_id)

        # 3. Save structured JSON locally
        parsed_path = os.path.join(DATA_DIR, "parsed", f"{cand_id}.json")
        os.makedirs(os.path.dirname(parsed_path), exist_ok=True)
        with open(parsed_path, "w", encoding="utf-8") as f:
            f.write(profile.model_dump_json(indent=2))
        
        # 4. Generate candidate embedding
        print(f"Generating embedding for candidate: {cand_id}...")
        get_or_create_candidate_embedding(cand_id, profile.summary + " " + " ".join(profile.skills))

        # 5. Automatically regenerate recruiter HTML reports
        print("Re-compiling recruiter dashboard report...")
        generate_recruiter_report()

        return {
            "status": "success",
            "message": f"Successfully parsed and embedded candidate {cand_id}",
            "candidate": profile
        }

    except Exception as e:
        print(f"Failed to process candidate {cand_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to process candidate: {str(e)}")

@app.post("/ocr")
async def run_ocr_endpoint(file: UploadFile = File(...)):
    inbox_dir = os.path.join(DATA_DIR, "inbox")
    os.makedirs(inbox_dir, exist_ok=True)
    temp_path = os.path.join(inbox_dir, f"ocr_upload_{SystemTimeMs()}.pdf")
    
    try:
        # Save temp file
        with open(temp_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)

        # Run OCR
        ocr_text = extract_text_from_pdf_ocr(temp_path)
        
        # Clean up temp file
        if os.path.exists(temp_path):
            os.remove(temp_path)

        return {"text": ocr_text}
    except Exception as e:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise HTTPException(status_code=500, detail=f"OCR execution failed: {str(e)}")

def SystemTimeMs() -> int:
    import time
    return int(time.time() * 1000)

@app.get("/candidates")
async def list_candidates() -> List[Dict[str, Any]]:
    parsed_dir = os.path.join(DATA_DIR, "parsed")
    candidates = []
    if os.path.exists(parsed_dir):
        for file in glob.glob(os.path.join(parsed_dir, "*.json")):
            try:
                with open(file, "r", encoding="utf-8") as f:
                    candidates.append(json.load(f))
            except Exception as e:
                print(f"Error loading candidate JSON {file}: {e}")
    return candidates

@app.get("/candidates/{cand_id}")
async def get_candidate(cand_id: str):
    parsed_file = os.path.join(DATA_DIR, "parsed", f"{cand_id}.json")
    if not os.path.exists(parsed_file):
        raise HTTPException(status_code=404, detail=f"Candidate {cand_id} structured profile not found")
    with open(parsed_file, "r", encoding="utf-8") as f:
        return json.load(f)

@app.get("/candidates/{cand_id}/raw")
async def get_candidate_raw_text(cand_id: str):
    raw_path = os.path.join(DATA_DIR, "raw_text", f"{cand_id}.txt")
    if not os.path.exists(raw_path):
        raise HTTPException(status_code=404, detail=f"Candidate {cand_id} raw text not found")
    with open(raw_path, "r", encoding="utf-8") as f:
        return {"candidate_id": cand_id, "raw_text": f.read()}

@app.get("/candidates/{cand_id}/resume")
async def download_candidate_resume(cand_id: str):
    resumes_dir = os.path.join(DATA_DIR, "resumes")
    # Search for cand_id with any extension (pdf, docx, doc)
    matching_files = glob.glob(os.path.join(resumes_dir, f"{cand_id}.*"))
    if not matching_files:
        raise HTTPException(status_code=404, detail=f"Resume file not found for candidate {cand_id}")
    
    file_path = matching_files[0]
    return FileResponse(file_path, filename=os.path.basename(file_path))

@app.get("/jobs")
async def list_jobs():
    jds_dir = os.path.join(DATA_DIR, "jds")
    jds = []
    if os.path.exists(jds_dir):
        for file in glob.glob(os.path.join(jds_dir, "*.txt")):
            with open(file, "r", encoding="utf-8") as f:
                content = f.read()
            jd_id = os.path.basename(file)[:-4]
            from python.app.scorer import parse_job_description
            metadata = parse_job_description(content)
            jds.append({
                "job_id": jd_id,
                "title": metadata["title"],
                "min_experience": metadata["min_experience"],
                "mandatory_skills": metadata["mandatory_skills"],
                "domain": metadata["domain"],
                "education": metadata["education"]
            })
    return jds

@app.get("/scores")
async def list_scores():
    scores_dir = os.path.join(DATA_DIR, "scores")
    scores = []
    if os.path.exists(scores_dir):
        for file in glob.glob(os.path.join(scores_dir, "*.json")):
            try:
                with open(file, "r", encoding="utf-8") as f:
                    scores.append(json.load(f))
            except Exception as e:
                print(f"Error loading score file {file}: {e}")
    return scores

@app.get("/reports/latest", response_class=HTMLResponse)
async def get_latest_report():
    report_path = os.path.join(DATA_DIR, "reports", "latest.html")
    if not os.path.exists(report_path):
        # Force generate if it doesn't exist
        try:
            generate_recruiter_report()
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to generate recruiter report: {str(e)}")
            
    if not os.path.exists(report_path):
        return HTMLResponse("<h3>No recruiter reports successfully generated yet. Please process some resumes.</h3>")
        
    with open(report_path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())
