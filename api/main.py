"""
MSME Financial Health Card - API layer

Endpoints:
  GET  /msmes                       - list all scored MSMEs (summary fields)
  GET  /msmes/{msme_id}             - full score breakdown for one MSME
  GET  /msmes/{msme_id}/explanation - plain-language LLM explanation of the score

Run: uvicorn api.main:app --reload --port 8000
Requires: GROQ_API_KEY environment variable for the explanation endpoint.

Environment variables:
  GROQ_API_KEY       - required for the /explanation endpoint. Read from the
                       environment only - never hardcoded here.
  ALLOWED_ORIGINS    - comma-separated list of origins allowed to call this API
                       (e.g. the deployed Vercel frontend URL). Defaults to the
                       Vite local dev origin, http://localhost:5173.
  PORT               - not read here; set by the process manager (Render) and
                       passed to uvicorn's --port flag at the process level.
"""

import json
import os

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from groq import Groq

load_dotenv()  # loads .env for local dev only; a no-op if the file doesn't exist.
# Never overrides real environment variables already set (e.g. by Render).

SCORED_DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "msme_scored.json")
EXPLANATION_MODEL = "llama-3.3-70b-versatile"

ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

app = FastAPI(title="MSME Financial Health Card API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

_scored_by_id = {}
_explanation_cache = {}


@app.on_event("startup")
def load_data():
    with open(SCORED_DATA_PATH) as f:
        records = json.load(f)
    _scored_by_id.clear()
    _scored_by_id.update({r["msme_id"]: r for r in records})


@app.get("/")
def root():
    return {"status": "ok", "service": "msme-financial-health-card-api"}


@app.get("/msmes")
def list_msmes():
    return [
        {
            "msme_id": r["msme_id"],
            "business_name": r["business_name"],
            "sector": r["sector"],
            "state": r["state"],
            "city": r["city"],
            "overall_score": r["overall_score"],
            "risk_band": r["risk_band"],
            "thin_file": r["thin_file"],
        }
        for r in _scored_by_id.values()
    ]


@app.get("/msmes/{msme_id}")
def get_msme(msme_id: str):
    record = _scored_by_id.get(msme_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"MSME '{msme_id}' not found")
    return record


def _build_explanation_prompt(record):
    ss = record["sub_scores"]
    lines = [
        f"Business: {record['business_name']} ({record['sector']}, {record['city']}, {record['state']})",
        f"Years in operation: {record['years_in_operation']}",
        f"Overall Health Card score: {record['overall_score']}/100 ({record['risk_band']})",
        f"Thin-file / low digital footprint flag: {record['thin_file']}",
        "",
        "Sub-scores (0-100):",
    ]
    for key, data in ss.items():
        label = key.replace("_", " ").title()
        lines.append(f"- {label}: {data['score']} (confidence: {data['confidence']}, details: {data['details']})")
    return "\n".join(lines)


@app.get("/msmes/{msme_id}/explanation")
def get_explanation(msme_id: str):
    record = _scored_by_id.get(msme_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"MSME '{msme_id}' not found")

    if msme_id in _explanation_cache:
        return {"msme_id": msme_id, "explanation": _explanation_cache[msme_id]}

    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="GROQ_API_KEY environment variable is not set on the server.",
        )

    client = Groq(api_key=api_key)

    system_prompt = (
        "You are a credit analyst explaining an MSME Financial Health Card score to a "
        "bank relationship manager who is not a data scientist. Given the sub-scores and "
        "raw details below, write a plain-language explanation (3-5 sentences) covering: "
        "(1) the overall picture, (2) the strongest signal, (3) the weakest signal or main "
        "risk, and (4) if the business has a low digital footprint, note that the score "
        "reflects limited data rather than necessarily poor creditworthiness. Do not "
        "invent numbers not given below. Do not use markdown formatting."
    )

    response = client.chat.completions.create(
        model=EXPLANATION_MODEL,
        max_tokens=500,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": _build_explanation_prompt(record)},
        ],
    )

    explanation = response.choices[0].message.content or ""
    _explanation_cache[msme_id] = explanation

    return {"msme_id": msme_id, "explanation": explanation}
