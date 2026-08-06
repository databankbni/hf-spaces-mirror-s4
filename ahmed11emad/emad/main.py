import os
import json
from typing import List

from fastapi import FastAPI
from pydantic import BaseModel
from groq import Groq

app = FastAPI(title="Reverse AI Matcher API")

client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

SYSTEM_PROMPT = """
You are an expert ATS recruiter.

Your task is to compare ONE candidate against MULTIPLE job descriptions.

Rules:

- Understand the candidate's job title.
- Understand the candidate's skills.
- Understand each job description even if it is very long.
- Match semantically, not only by keyword overlap.
- Be realistic and strict.
- Return ONLY valid JSON.
- Do NOT use markdown.
- Sort the jobs from highest match score to lowest.

Return exactly this JSON format:

[
  {
    "job_index":1,
    "job_title":"",
    "match_score":95,
    "matching_skills":[],
    "missing_skills":[],
    "reason":""
  }
]
"""


class JobRequest(BaseModel):
    id: int
    description: str


class MatchRequest(BaseModel):
    cv_title: str
    cv_skills: List[str]
    jobs: List[JobRequest]


@app.get("/")
def home():
    return {
        "status": "running",
        "message": "Reverse AI Matcher API"
    }


@app.post("/match")
def match(data: MatchRequest):

    jobs_text = ""

    for job in data.jobs:
        jobs_text += f"""

Job ID: {job.id}

{job.description}

"""

    prompt = f"""
Candidate Job Title:

{data.cv_title}

Candidate Skills:

{", ".join(data.cv_skills)}

Job Descriptions:

{jobs_text}
"""

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        temperature=0,
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    content = response.choices[0].message.content.strip()

    if content.startswith("```"):
        content = content.replace("```json", "")
        content = content.replace("```", "").strip()

    try:
        result = json.loads(content)

        return {
            "success": True,
            "results": result
        }

    except Exception:

        return {
            "success": False,
            "raw_response": content
        }