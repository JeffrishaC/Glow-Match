import os
from pathlib import Path

from dotenv import load_dotenv
from typing import Dict

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.models import MatchResponse, QuizAnswers
from app.services.dataset_loader import load_catalog
from app.services.groq_advisor import generate_personalized_advice, interpret_quiz_nuance
from app.services.matcher import match_all_categories
from app.services.quiz_engine import get_next_question, load_quiz, validate_quiz


load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="Shade & Undertone Matcher",
    description="Camera-free skin tone & undertone quiz with Groq-powered explanations and CSV catalog matching.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def warm_catalog() -> None:
    load_catalog()
    problems = validate_quiz(load_quiz())
    if problems:
        raise RuntimeError("quiz.json has problems:\n- " + "\n- ".join(problems))


@app.get("/api/health")
def health_check() -> dict:
    catalog = load_catalog()
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    groq_configured = bool(api_key and api_key != "your_groq_api_key_here")
    return {
        "status": "ok",
        "groq_configured": groq_configured,
        "catalog_counts": {k: len(v) for k, v in catalog.items()},
    }


class QuizState(BaseModel):
    answers: Dict[str, str] = {}


@app.post("/api/quiz/next")
def quiz_next(state: QuizState) -> dict:
    """Given the answers so far, return the next question (or {"done": true})."""
    return get_next_question(state.answers)


@app.post("/api/match", response_model=MatchResponse)
def match_shades(answers: QuizAnswers) -> MatchResponse:
    catalog = load_catalog()
    if not catalog["foundation"] or not catalog["concealer"] or not catalog["lipstick"]:
        raise HTTPException(status_code=500, detail="Product catalog failed to load.")

    # Step 1: Groq LLM refines subtle undertone nuance & formula keywords from quiz answers
    llm_nuance, nuance_used = interpret_quiz_nuance(answers)

    # Step 2: Color-science + undertone engine matches top foundations, concealers, lipsticks
    profile, foundations, concealers, lipsticks = match_all_categories(
        catalog, answers, llm_nuance=llm_nuance
    )

    # Step 3: Groq LLM explains the user's skin profile and why each unfamiliar online product fits
    summary, reasons, tips, advice_used, model_name = generate_personalized_advice(
        profile, answers, foundations, concealers, lipsticks
    )

    profile.summary = summary
    for group in (foundations, concealers, lipsticks):
        for item in group:
            item.why_it_fits = reasons.get(item.id, "")

    return MatchResponse(
        profile=profile,
        foundations=foundations,
        concealers=concealers,
        lipsticks=lipsticks,
        routine_tips=tips,
        llm_powered=(nuance_used or advice_used),
        llm_model=model_name,
    )


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))
