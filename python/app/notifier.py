import os
import smtplib
import json
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from python.app.config import load_system_config

def send_daily_summary_email(candidates_count: int, jobs_count: int, jobs: list, scores: list):
    """Generates and sends the daily summary email about processed resumes and candidate rankings."""
    cfg = load_system_config()
    
    # Check if SMTP is enabled
    smtp_enabled = cfg.get("smtp_enabled", False)
    smtp_host = cfg.get("smtp_host", "smtp.example.com")
    smtp_port = cfg.get("smtp_port", 587)
    smtp_ssl = cfg.get("smtp_ssl", True)
    smtp_username = cfg.get("smtp_username", "recruiter@example.com")
    smtp_password = cfg.get("smtp_password", "password")
    smtp_from = cfg.get("smtp_from", "recruiter@example.com")
    smtp_to = cfg.get("smtp_to", "hiring.manager@example.com")

    # Always generate a local log file of the email summary for inspectability,
    # even if SMTP is disabled or not configured.
    data_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../data"))
    logs_dir = os.path.join(data_dir, "logs")
    os.makedirs(logs_dir, exist_ok=True)
    
    date_str = datetime.now().strftime("%Y-%m-%d")
    email_log_path = os.path.join(logs_dir, f"email_summary_{date_str}.json")

    # Group scores by Job Description
    ranking_by_job = {}
    for job in jobs:
        ranking_by_job[job["id"]] = {
            "title": job["title"],
            "candidates": []
        }
    
    for score in scores:
        job_id = score["job_id"]
        if job_id in ranking_by_job:
            ranking_by_job[job_id]["candidates"].append({
                "name": score["candidate"]["name"],
                "score": score["overall_score"],
                "email": score["candidate"].get("email", "N/A"),
                "experience": score["candidate"].get("experience_years", 0),
                "strengths": score["strengths"][:3],  # top 3 strengths
                "missing_skills": score["missing_skills"]
            })

    summary_data = {
        "date": date_str,
        "total_resumes_processed": candidates_count,
        "total_active_jobs": jobs_count,
        "rankings": ranking_by_job
    }

    # Save to local filesystem for inspectability
    try:
        with open(email_log_path, "w", encoding="utf-8") as f:
            json.dump(summary_data, f, indent=2)
        print(f"[Notifier] Email summary logged locally at {email_log_path}")
    except Exception as e:
        print(f"[Notifier] Failed to write local email log: {e}")

    # If SMTP is disabled or using default example placeholders, skip the network call
    if not smtp_enabled or smtp_host == "smtp.example.com" or smtp_username == "recruiter@example.com":
        print("[Notifier] SMTP is disabled or default credentials are in use. Skipping SMTP transmission.")
        return False

    try:
        # Build beautiful HTML body for email
        html_body = f"""
        <html>
        <head>
            <style>
                body {{ font-family: 'Segoe UI', Arial, sans-serif; color: #2c3e50; line-height: 1.6; background-color: #f8f9fa; margin: 0; padding: 20px; }}
                .container {{ max-width: 600px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); border-top: 5px solid #4a90e2; }}
                h2 {{ color: #2c3e50; margin-top: 0; }}
                .meta-box {{ background: #eef2f7; padding: 15px; border-radius: 6px; margin-bottom: 25px; }}
                .meta-item {{ font-size: 14px; margin-bottom: 8px; }}
                .meta-item strong {{ color: #4a90e2; }}
                .job-section {{ margin-bottom: 30px; border-bottom: 1px solid #eef2f7; padding-bottom: 20px; }}
                .job-title {{ font-size: 18px; font-weight: bold; color: #2c3e50; margin-bottom: 12px; }}
                .candidate-row {{ background: #f8f9fa; padding: 12px; margin-bottom: 8px; border-radius: 4px; border-left: 3px solid #2ecc71; }}
                .cand-name {{ font-weight: bold; font-size: 15px; display: inline-block; }}
                .cand-score {{ float: right; color: #2ecc71; font-weight: bold; }}
                .cand-details {{ font-size: 13px; color: #7f8c8d; margin-top: 4px; }}
                .footer {{ text-align: center; font-size: 12px; color: #bdc3c7; margin-top: 30px; border-top: 1px dashed #eef2f7; padding-top: 15px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <h2>Daily Shortlisting Summary Report</h2>
                <div class="meta-box">
                    <div class="meta-item"><strong>Date:</strong> {date_str}</div>
                    <div class="meta-item"><strong>Total Resumes Processed:</strong> {candidates_count}</div>
                    <div class="meta-item"><strong>Active Job Openings:</strong> {jobs_count}</div>
                </div>
        """

        for job_id, job_info in ranking_by_job.items():
            html_body += f"""
                <div class="job-section">
                    <div class="job-title">📍 {job_info['title']}</div>
            """
            if not job_info['candidates']:
                html_body += "<p style='font-size: 14px; color: #7f8c8d; font-style: italic;'>No matching candidates found for this JD yet.</p>"
            else:
                for cand in job_info['candidates']:
                    strengths_str = ", ".join(cand['strengths'])
                    html_body += f"""
                    <div class="candidate-row">
                        <span class="cand-name">👤 {cand['name']}</span>
                        <span class="cand-score">{int(cand['score'])}%</span>
                        <div class="cand-details">
                            <strong>Experience:</strong> {cand['experience']} years | <strong>Email:</strong> {cand['email']}<br/>
                            <strong>Strengths:</strong> {strengths_str}
                        </div>
                    </div>
                    """
            html_body += "</div>"

        html_body += f"""
                <div class="footer">
                    This is an automated report generated by the AI Resume Shortlisting System.<br/>
                    Recruiter Dashboard can be inspected locally at <a href="http://localhost:8082/reports/latest">http://localhost:8082/reports/latest</a>
                </div>
            </div>
        </body>
        </html>
        """

        # Create multi-part message
        msg = MIMEMultipart()
        msg['Subject'] = f"Daily Resume Shortlisting Summary - {date_str}"
        msg['From'] = smtp_from
        msg['To'] = smtp_to

        # Attach HTML body
        msg.attach(MIMEText(html_body, 'html'))

        # Attach latest report as an attachment
        latest_report_path = os.path.join(data_dir, "reports", "latest.html")
        if os.path.exists(latest_report_path):
            try:
                with open(latest_report_path, "rb") as f:
                    part = MIMEApplication(f.read(), Name=f"latest_report_{date_str}.html")
                part['Content-Disposition'] = f'attachment; filename="latest_report_{date_str}.html"'
                msg.attach(part)
                print("[Notifier] Attached latest HTML report to summary email.")
            except Exception as attachment_err:
                print(f"[Notifier] Failed to attach report: {attachment_err}")

        # Send SMTP email
        print(f"[Notifier] Connecting to SMTP server: {smtp_host}:{smtp_port}...")
        if smtp_ssl:
            server = smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=10)
        else:
            server = smtplib.SMTP(smtp_host, smtp_port, timeout=10)
            server.starttls()

        server.login(smtp_username, smtp_password)
        server.sendmail(smtp_from, [smtp_to], msg.as_string())
        server.quit()
        print(f"[Notifier] Daily summary email successfully sent to {smtp_to}!")
        return True
    except Exception as e:
        print(f"[Notifier] Error sending email via SMTP: {e}")
        return False
