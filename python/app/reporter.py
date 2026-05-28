import os
import json
from datetime import datetime
from jinja2 import Environment, FileSystemLoader
from python.app.config import load_system_config
from python.app.scorer import parse_job_description, calculate_score

def generate_recruiter_report():
    data_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../data"))
    parsed_dir = os.path.join(data_dir, "parsed")
    jds_dir = os.path.join(data_dir, "jds")
    reports_dir = os.path.join(data_dir, "reports")
    raw_text_dir = os.path.join(data_dir, "raw_text")

    os.makedirs(reports_dir, exist_ok=True)

    # 1. Read all Job Descriptions
    jds = []
    if os.path.exists(jds_dir):
        for file_name in os.listdir(jds_dir):
            if file_name.endswith(".txt"):
                file_path = os.path.join(jds_dir, file_name)
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        text = f.read()
                    metadata = parse_job_description(text)
                    jd_id = file_name[:-4] # remove extension
                    jds.append({
                        "id": jd_id,
                        "title": metadata["title"],
                        "min_experience": metadata["min_experience"],
                        "domain": metadata["domain"],
                        "metadata": metadata
                    })
                except Exception as e:
                    print(f"Error parsing JD {file_name}: {e}")

    # 2. Read all Candidate profiles
    candidates = {}
    if os.path.exists(parsed_dir):
        for file_name in os.listdir(parsed_dir):
            if file_name.endswith(".json"):
                file_path = os.path.join(parsed_dir, file_name)
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        cand_profile = json.load(f)
                    cand_id = cand_profile.get("candidate_id")
                    candidates[cand_id] = cand_profile
                except Exception as e:
                    print(f"Error loading Candidate JSON {file_name}: {e}")

    # 3. Calculate scores for all active candidates against all Job Descriptions
    scores = []
    top_score = 0.0

    for jd in jds:
        jd_id = jd["id"]
        jd_metadata = jd["metadata"]
        
        for cand_id, cand_profile in candidates.items():
            # Get raw text
            text_path = os.path.join(raw_text_dir, f"{cand_id}.txt")
            raw_text = ""
            if os.path.exists(text_path):
                try:
                    with open(text_path, "r", encoding="utf-8") as f:
                        raw_text = f.read()
                except Exception as e:
                    print(f"Error reading raw text for {cand_id}: {e}")
            
            # Map to CandidateProfile object
            from python.app.schemas import CandidateProfile
            cand_obj = CandidateProfile(**cand_profile)
            
            match_res = calculate_score(cand_obj, jd_metadata, raw_text)
            
            # Save score file locally
            scores_dir = os.path.join(data_dir, "scores")
            os.makedirs(scores_dir, exist_ok=True)
            cand_score_file = os.path.join(scores_dir, f"{cand_id}_{jd_id}.json")
            with open(cand_score_file, "w", encoding="utf-8") as f:
                json.dump(match_res, f, indent=2)

            if match_res["status"] == "matched":
                score_val = match_res["overall_score"]
                if score_val > top_score:
                    top_score = score_val

                scores.append({
                    "job_id": jd_id,
                    "candidate": cand_profile,
                    "overall_score": score_val,
                    "strengths": match_res["strengths"],
                    "weaknesses": match_res["weaknesses"],
                    "warnings": match_res["warnings"],
                    "missing_skills": match_res["missing_skills"]
                })

    # Sort scores descending
    scores.sort(key=lambda s: s["overall_score"], reverse=True)

    # 4. Compile HTML using Jinja2
    template_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../templates"))
    env = Environment(loader=FileSystemLoader(template_dir))
    template = env.get_template("report_template.html")

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    html_content = template.render(
        generation_date=now_str,
        total_resumes=len(candidates),
        total_jobs=len(jds),
        top_score=int(top_score),
        jobs=jds,
        scores=scores
    )

    # Write reports
    date_suffix = datetime.now().strftime("%Y%m%d")
    report_file = os.path.join(reports_dir, f"report_{date_suffix}.html")
    latest_file = os.path.join(reports_dir, "latest.html")

    with open(report_file, "w", encoding="utf-8") as f:
        f.write(html_content)
    with open(latest_file, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"Recruiter HTML report successfully generated at {report_file} and latest.html")

    # 5. Trigger Daily Summary Email Notification
    try:
        from python.app.notifier import send_daily_summary_email
        send_daily_summary_email(len(candidates), len(jds), jds, scores)
    except Exception as email_err:
        print(f"Failed to trigger email notification: {email_err}")

