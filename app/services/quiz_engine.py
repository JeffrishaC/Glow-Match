"""Quiz engine: reads data/quiz.json and decides which question comes next.

The browser never sees the rules. It only receives the question that passed them,
with the options and the texts already resolved for this person's answers.

Rule language (used by ask_if, show_if and text "when"):
    {"skin_depth": ["fair", "light"]}      this answer is one of these values
    {"a": [...], "b": [...]}               every key must match (AND)
    {"any_of": [rule, rule]}               at least one rule matches (OR)
    {"not": rule}                          the rule does not match
    {"ref": "name"} / {"ref": ["a", "b"]}  reuse named rules from the "rules" section (AND)

Text language (label, desc, hint, placeholder, text):
    "plain string"
    {"first": [{"when": rule, "text": "..."}, {"text": "fallback"}]}   first match wins
    {"all":   [{"text": "..."}, {"when": rule, "text": "..."}]}       every match, joined
"""
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

QUIZ_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "quiz.json"
IMAGE_BASE = "/static/img/"

# Layout names the browser knows how to draw (keep in sync with LAYOUTS in static/app.js)
VALID_LAYOUTS = {
    "face_grid", "photo_card", "sun_card", "photo_top",
    "photo_left", "photo_right", "arm_photo", "text_only", "textarea",
}

# Used when an image name contains {some_id} but that question was not answered
TEMPLATE_FALLBACK = "medium"

TEXT_FIELDS = ("text", "hint", "placeholder")
OPTION_TEXT_FIELDS = ("label", "desc")


def load_quiz() -> Dict[str, Any]:
    # Read on every call (the file is tiny) so edits to quiz.json show up without a restart.
    with open(QUIZ_PATH, encoding="utf-8") as f:
        return json.load(f)


# --------------------------------------------------------------------------- rules
def rule_passes(rule: Optional[Dict[str, Any]], answers: Dict[str, str],
                named: Optional[Dict[str, Any]] = None) -> bool:
    if not rule:
        return True
    named = named or {}
    for key, value in rule.items():
        if key == "any_of":
            ok = any(rule_passes(r, answers, named) for r in value)
        elif key == "not":
            ok = not rule_passes(value, answers, named)
        elif key == "ref":
            names = [value] if isinstance(value, str) else value
            ok = all(rule_passes(named[n], answers, named) for n in names)
        else:
            ok = answers.get(key) in value
        if not ok:
            return False
    return True


def rule_questions(rule: Optional[Dict[str, Any]], named: Dict[str, Any],
                   _stack: tuple = ()) -> Set[str]:
    """All question ids a rule looks at (named rules are expanded)."""
    found: Set[str] = set()
    for key, value in (rule or {}).items():
        if key == "any_of":
            for r in value:
                found |= rule_questions(r, named, _stack)
        elif key == "not":
            found |= rule_questions(value, named, _stack)
        elif key == "ref":
            for n in ([value] if isinstance(value, str) else value):
                if n in _stack:
                    raise ValueError(f"named rules refer to each other in a loop: {n}")
                found |= rule_questions(named[n], named, _stack + (n,))  # KeyError = unknown rule name
        else:
            found.add(key)
    return found


# --------------------------------------------------------------------------- texts
def resolve_text(value: Any, answers: Dict[str, str], named: Dict[str, Any]) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if "first" in value:
        for v in value["first"]:
            if rule_passes(v.get("when"), answers, named):
                return v["text"]
        return ""
    if "all" in value:
        return " ".join(v["text"] for v in value["all"] if rule_passes(v.get("when"), answers, named))
    return ""


def _text_variants(value: Any) -> List[Dict[str, Any]]:
    if isinstance(value, dict):
        return value.get("first", []) + value.get("all", [])
    return []


# --------------------------------------------------------------------------- validation
def validate_quiz(quiz: Dict[str, Any]) -> List[str]:
    """Return a list of human-readable problems (empty list = quiz.json is fine)."""
    errors: List[str] = []
    named = quiz.get("rules", {})
    seen: List[str] = []

    def check_rule(where: str, rule: Optional[Dict[str, Any]]) -> None:
        try:
            refs = rule_questions(rule, named)
        except (ValueError, AttributeError, TypeError) as e:
            errors.append(f"{where}: bad rule ({e})")
            return
        except KeyError as e:
            errors.append(f"{where}: unknown named rule {e}")
            return
        for ref in sorted(refs):
            if ref not in seen:
                errors.append(f"{where}: rule refers to {ref!r}, which is not an earlier question")

    for q in quiz.get("questions", []):
        qid = q.get("id")
        if not qid:
            errors.append("A question has no 'id'.")
            continue
        if qid in seen:
            errors.append(f"Duplicate question id: {qid}")
        if q.get("layout") not in VALID_LAYOUTS:
            errors.append(f"{qid}: unknown layout {q.get('layout')!r}")
        if q.get("layout") != "textarea" and not q.get("options"):
            errors.append(f"{qid}: no options")
        check_rule(f"{qid}.ask_if", q.get("ask_if"))
        for f in TEXT_FIELDS:
            for v in _text_variants(q.get(f)):
                check_rule(f"{qid}.{f}", v.get("when"))
        for o in q.get("options", []):
            where = f"{qid}/{o.get('value')}"
            check_rule(f"{where}.show_if", o.get("show_if"))
            for f in OPTION_TEXT_FIELDS:
                for v in _text_variants(o.get(f)):
                    check_rule(f"{where}.{f}", v.get("when"))
        seen.append(qid)
    return errors


# --------------------------------------------------------------------------- choosing
def visible_options(q: Dict[str, Any], answers: Dict[str, str], named: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [o for o in q.get("options", []) if rule_passes(o.get("show_if"), answers, named)]


def is_askable(q: Dict[str, Any], answers: Dict[str, str], named: Dict[str, Any]) -> bool:
    if not rule_passes(q.get("ask_if"), answers, named):
        return False
    if q.get("layout") != "textarea" and not visible_options(q, answers, named):
        return False  # every option was hidden, so skip the question
    return True


def _might_be_asked(q: Dict[str, Any], answers: Dict[str, str], named: Dict[str, Any], pending: set) -> bool:
    """For the 'Step X of Y' estimate: count a question if it can be asked now, or if it
    depends on a question that can still be asked (not one that was already skipped)."""
    if is_askable(q, answers, named):
        return True
    return any(ref in pending for ref in rule_questions(q.get("ask_if"), named))


def _image_url(path: str, answers: Dict[str, str]) -> str:
    filled = re.sub(r"\{(\w+)\}", lambda m: str(answers.get(m.group(1), TEMPLATE_FALLBACK)), path)
    return IMAGE_BASE + filled


def _public_question(q: Dict[str, Any], answers: Dict[str, str], named: Dict[str, Any]) -> Dict[str, Any]:
    options = []
    for o in visible_options(q, answers, named):
        label = resolve_text(o.get("label"), answers, named)
        options.append({
            "value": o["value"],
            "label": label,
            "desc": resolve_text(o.get("desc"), answers, named),
            "alt": o.get("alt", label),
            "image": _image_url(o["image"], answers) if o.get("image") else None,
            "default": bool(o.get("default")),
            "note": resolve_text(o.get("note"), answers, named),
        })
    return {
        "id": q["id"],
        "section": q.get("section", ""),
        "text": resolve_text(q.get("text"), answers, named),
        "hint": resolve_text(q.get("hint"), answers, named),
        "layout": q["layout"],
        "placeholder": resolve_text(q.get("placeholder"), answers, named),
        "max_length": q.get("max_length", 400),
        "options": options,
    }


def get_next_question(answers: Dict[str, str]) -> Dict[str, Any]:
    quiz = load_quiz()
    problems = validate_quiz(quiz)  # cheap, and protects against a bad edit made while running
    if problems:
        raise ValueError("quiz.json has problems: " + "; ".join(problems))

    named = quiz.get("rules", {})
    questions = quiz["questions"]
    ids = {q["id"] for q in questions}
    answered = [a for a in answers if a in ids]

    unanswered = [q for q in questions if q["id"] not in answers]
    nxt = next((q for q in unanswered if is_askable(q, answers, named)), None)
    if nxt is None:
        return {"done": True}

    pending: set = set()  # ids of unanswered questions that may still appear (quiz order)
    for q in unanswered:
        if q is nxt or _might_be_asked(q, answers, named, pending):
            pending.add(q["id"])
    return {
        "done": False,
        "question": _public_question(nxt, answers, named),
        "step": len(answered) + 1,
        "total": len(answered) + len(pending),  # estimate: can only shrink as answers come in
    }