from pydantic import BaseModel, Field
from typing import List, Optional

class CandidateProfile(BaseModel):
    candidate_id: str = Field(..., description="Unique candidate identifier, e.g. cand_0001")
    name: str = Field(..., description="Full name of the candidate")
    email: str = Field("", description="Email address extracted from the resume")
    phone: str = Field("", description="Phone number extracted from the resume")
    location: str = Field("", description="Current location/city/country of the candidate")
    linkedin: str = Field("", description="LinkedIn profile URL if available")
    github: str = Field("", description="GitHub profile URL if available")
    summary: str = Field("", description="Recruiter-friendly professional summary of the candidate")
    skills: List[str] = Field(default_factory=list, description="List of technical and soft skills, normalized")
    experience_years: Optional[float] = Field(None, description="Total years of professional experience")
    companies: List[str] = Field(default_factory=list, description="List of organizations the candidate has worked for")
    education: List[str] = Field(default_factory=list, description="List of degrees and educational institutions")
    projects: List[str] = Field(default_factory=list, description="List of notable projects mentioned in the resume")
    certifications: List[str] = Field(default_factory=list, description="List of certifications")
    current_company: Optional[str] = Field(None, description="Name of current employer")
    current_title: Optional[str] = Field(None, description="Current job title")
    notice_period_days: Optional[int] = Field(None, description="Notice period in days if mentioned")
    current_ctc: Optional[float] = Field(None, description="Current Compensation/Salary if mentioned")
    expected_ctc: Optional[float] = Field(None, description="Expected Compensation/Salary if mentioned")
    confidence_score: float = Field(0.0, description="Extraction confidence score from 0.0 to 1.0")

class ProcessRequest(BaseModel):
    candidate_id: str
    file_path: str
