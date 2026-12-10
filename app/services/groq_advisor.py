import json
import os
from typing import Dict, List, Optional, Tuple

from groq import Groq

from app.models import ProductRecommendation, QuizAnswers, SkinProfile


DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"


def _get_client() -> Optional[Groq]:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        return None
    return Groq(api_key=api_key)


def _get_model_name() -> str:
    return os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL


def interpret_quiz_nuance(answers: QuizAnswers) -> Tuple[Optional[Dict[str, object]], bool]:
    """
    LLM Purpose #1: Interpret borderline quiz answers and optional user skin notes
    into refined undertone nuances and formula keywords before product matching.
    """
    client = _get_client()
    if not client:
        return None, False

    model = _get_model_name()
    system_prompt = (
        "You are a cosmetic color-science analyst for an online, camera-free shade matcher. "
        "Your specific task is to interpret quiz answers and any user note to refine undertone nuance "
        "(e.g., Warm-Golden, Warm-Olive, Cool-Rosy, Neutral-Balanced, Neutral-Olive) and extract "
        "helpful formula keywords that exist in makeup product descriptions (e.g., matte, dewy, hydrating, "
        "oil-free, lightweight, full coverage, olive, creamy, sheer). "
        "Answers of 'unsure' or 'none' mean the user could not tell, so treat them as no signal. "
        "If 'lighting' is 'indoor' or 'makeup_memory', the answers are less reliable: prefer the more "
        "conservative, neutral-leaning nuance when signals conflict. "
        "Return strict JSON with keys: 'undertone_nuance' (string) and 'priority_keywords' (list of 2-4 lowercase words)."
    )

    user_payload = {
        "skin_depth": answers.skin_depth,
        "foundation_range": answers.foundation_range,
        "sun_reaction": answers.sun_reaction,
        "face_vs_arm": answers.face_vs_arm,
        "undertone_cast": answers.undertone_cast,
        "white_vs_cream": answers.white_vs_cream,
        "lighting": answers.lighting,
        "coverage_finish": answers.coverage_finish,
        "lipstick_vibe": answers.lipstick_vibe,
        "user_notes": answers.user_notes or "",
        **(answers.model_extra or {}),
    }

    try:
        completion = client.chat.completions.create(
            model=model,
            temperature=0.2,
            max_tokens=200,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(user_payload)},
            ],
        )
        content = completion.choices[0].message.content or "{}"
        parsed = json.loads(content)
        if isinstance(parsed, dict):
            return parsed, True
    except Exception:
        return None, False

    return None, False


def _lighting_tip(answers: QuizAnswers) -> Optional[str]:
    if answers.lighting == "indoor":
        return "You answered under indoor lights, which can shift how skin looks. Re-check your shade near a window in daylight before you buy."
    if answers.lighting == "makeup_memory":
        return "You answered while wearing makeup or from memory, so retake the quiz with bare skin in daylight for the most accurate shade."
    return None


def _fallback_advice(
    profile: SkinProfile,
    answers: QuizAnswers,
    foundations: List[ProductRecommendation],
    concealers: List[ProductRecommendation],
    lipsticks: List[ProductRecommendation],
) -> Tuple[str, Dict[str, str], List[str]]:
    clean_depth = profile.skin_depth_label.split("/")[0].strip().lower()
    clean_undertone = profile.undertone_nuance.replace("-", " ").lower()
    summary = (
        f"Based on your answers, you have a {clean_depth} skin tone "
        f"with a {clean_undertone} undertone. We picked makeup shades that blend "
        f"naturally into your skin without looking too grey or too bright."
    )


    reasons: Dict[str, str] = {}
    for p in foundations:
        reasons[p.id] = (
            f"Recommended because {p.brand}'s '{p.best_shade.colour_name}' shade ({p.best_shade.hex_value}) "
            f"matches your {profile.skin_depth_label.lower()} depth and {profile.undertone_nuance.lower()} undertone "
            f"while aligning with your {answers.coverage_finish.replace('_', ' ')} finish preference."
        )
    for p in concealers:
        reasons[p.id] = (
            f"Picked to brighten and blend seamlessly into {profile.skin_depth_label.lower()} skin: "
            f"shade '{p.best_shade.colour_name}' ({p.best_shade.hex_value}) sits just slightly lighter to lift shadows "
            f"without clashing with your {profile.undertone} undertone."
        )
    for p in lipsticks:
        reasons[p.id] = (
            f"Curated for your {profile.undertone_nuance.lower()} complexion and {answers.lipstick_vibe.replace('_', ' ')} "
            f"mood: '{p.best_shade.colour_name}' ({p.best_shade.hex_value}) harmonizes with your skin's natural pigment."
        )

    tips = [
        f"When shopping online for {profile.undertone_nuance} skin, verify shade descriptions rather than relying on bottle names alone.",
        "Apply your concealer slightly brighter only under the inner corners, and match your foundation along the jawline for a seamless blend.",
        f"Pair your {answers.coverage_finish.replace('_', ' ')} base with '{lipsticks[0].best_shade.colour_name if lipsticks else 'your matched lip shade'}' for a cohesive, balanced look.",
    ]
    lighting_tip = _lighting_tip(answers)
    if lighting_tip:
        tips.append(lighting_tip)
    return summary, reasons, tips


def generate_personalized_advice(
    profile: SkinProfile,
    answers: QuizAnswers,
    foundations: List[ProductRecommendation],
    concealers: List[ProductRecommendation],
    lipsticks: List[ProductRecommendation],
) -> Tuple[str, Dict[str, str], List[str], bool, Optional[str]]:
    """
    LLM Purpose #2: Explain the diagnosed skin tone/undertone and introduce the matched
    online catalog products (which the user does not know beforehand) with grounded shade advice.
    """
    client = _get_client()
    if not client:
        summary, reasons, tips = _fallback_advice(
            profile, answers, foundations, concealers, lipsticks
        )
        return summary, reasons, tips, False, None

    model = _get_model_name()

    def serialize_item(p: ProductRecommendation) -> Dict[str, object]:
        return {
            "id": p.id,
            "bucket": p.product_type,
            "brand": p.brand,
            "name": p.name,
            "category": p.category,
            "product_undertone": p.product_undertone,
            "best_shade_name": p.best_shade.colour_name,
            "best_shade_hex": p.best_shade.hex_value,
            "description": p.description[:180],
        }

    matched_items = (
        [serialize_item(p) for p in foundations]
        + [serialize_item(p) for p in concealers]
        + [serialize_item(p) for p in lipsticks]
    )

    system_prompt = (
        "You are a friendly online makeup shade helper. Use simple, everyday words that anyone "
        "of any age can easily understand—avoid technical beauty jargon like 'ashy casts' or 'undertone balance'. "
        "The user took a camera-free quiz and does NOT know the products in our database beforehand. "
        "Do NOT mention URLs or images. Only reference the exact products and shade names provided in the input JSON. "
        "Return strict JSON with keys:\n"
        "- 'profile_summary': 2 short, simple sentences explaining their skin tone and undertone.\n"
        "- 'product_reasons': object mapping each product 'id' (string) to a 1-2 sentence explanation "
        "in plain English of what the product is and why its shade fits their skin.\n"
        "- 'routine_tips': array of exactly 3 short, easy-to-follow tips for wearing this foundation, concealer, and lipstick together."
    )


    user_payload = {
        "diagnosed_profile": {
            "skin_depth": profile.skin_depth_label,
            "undertone": profile.undertone,
            "undertone_nuance": profile.undertone_nuance,
            "coverage_finish": answers.coverage_finish,
            "lipstick_vibe": answers.lipstick_vibe,
            "profile_clarity_percent": profile.confidence,
            "answer_conditions": answers.lighting,
            "user_notes": answers.user_notes or "",
        },
        "matched_products": matched_items,
    }

    try:
        completion = client.chat.completions.create(
            model=model,
            temperature=0.35,
            max_tokens=900,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(user_payload)},
            ],
        )
        content = completion.choices[0].message.content or "{}"
        parsed = json.loads(content)

        summary = str(parsed.get("profile_summary", "")).strip()
        raw_reasons = parsed.get("product_reasons", {})
        raw_tips = parsed.get("routine_tips", [])

        fb_summary, fb_reasons, fb_tips = _fallback_advice(
            profile, answers, foundations, concealers, lipsticks
        )

        final_summary = summary or fb_summary
        final_reasons = dict(fb_reasons)
        if isinstance(raw_reasons, dict):
            for pid, reason in raw_reasons.items():
                if str(pid) in final_reasons and str(reason).strip():
                    final_reasons[str(pid)] = str(reason).strip()

        final_tips = (
            [str(t).strip() for t in raw_tips if str(t).strip()][:3]
            if isinstance(raw_tips, list) and len(raw_tips) >= 1
            else fb_tips
        )
        lighting_tip = _lighting_tip(answers)
        if lighting_tip and lighting_tip not in final_tips:
            final_tips = final_tips + [lighting_tip]
        return final_summary, final_reasons, final_tips, True, model
    except Exception:
        summary, reasons, tips = _fallback_advice(
            profile, answers, foundations, concealers, lipsticks
        )
        return summary, reasons, tips, False, None