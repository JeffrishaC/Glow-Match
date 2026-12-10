import random

from app.models import QuizAnswers
from app.services.matcher import diagnose_skin_profile
from app.services.quiz_engine import get_next_question, load_quiz, validate_quiz


def nxt(answers):
    if answers:  # lighting is now the first question
        answers = {"lighting": "daylight", **answers}
    r = get_next_question(answers)
    return None if r["done"] else r["question"]


def qid(answers):
    q = nxt(answers)
    return None if q is None else q["id"]


def values(answers):
    return [o["value"] for o in nxt(answers)["options"]]


# ---------------------------------------------------------------- file health
def test_quiz_json_is_valid():
    assert validate_quiz(load_quiz()) == []


def test_validator_catches_bad_rules():
    quiz = load_quiz()
    quiz["questions"][1]["ask_if"] = {"ref": "no_such_rule"}
    quiz["questions"][2]["ask_if"] = {"face_vs_arm": ["same"]}      # a LATER question
    errors = " ".join(validate_quiz(quiz))
    assert "no_such_rule" in errors and "face_vs_arm" in errors


def test_validator_catches_rule_loops():
    quiz = load_quiz()
    quiz["rules"]["a"] = {"ref": "b"}
    quiz["rules"]["b"] = {"ref": "a"}
    quiz["questions"][1]["ask_if"] = {"ref": "a"}
    assert any("loop" in e for e in validate_quiz(quiz))


# ---------------------------------------------------------------- Q1, Q2
def test_first_question_is_lighting():
    assert qid({}) == "lighting"
    assert qid({"lighting": "daylight"}) == "skin_depth"


def test_foundation_shades_follow_depth_but_none_and_unsure_stay():
    fair = values({"skin_depth": "fair"})
    assert "deep" not in fair and "lightest" in fair
    assert "none" in fair and "unsure" in fair
    deep = values({"skin_depth": "deep"})
    assert "lightest" not in deep and "deep" in deep
    assert "none" in deep and "unsure" in deep


# ---------------------------------------------------------------- Q3 sun reaction
def test_q3_skipped_when_foundation_matches_depth():
    answers = {"skin_depth": "medium", "foundation_range": "medium"}
    assert qid(answers) == "undertone_cast"      # Q3 and Q4 both skipped


def test_q3_asked_when_foundation_does_not_match_or_is_unknown():
    assert qid({"skin_depth": "medium", "foundation_range": "light"}) == "sun_reaction"
    assert qid({"skin_depth": "fair", "foundation_range": "none"}) == "sun_reaction"
    assert qid({"skin_depth": "deep", "foundation_range": "unsure"}) == "sun_reaction"


def test_q3_hides_options_that_do_not_fit_depth():
    fair = values({"skin_depth": "fair", "foundation_range": "unsure"})
    assert "never_burns" not in fair and "rarely_burns" not in fair and "always_burns" in fair
    deep = values({"skin_depth": "deep", "foundation_range": "unsure"})
    assert deep == ["rarely_burns", "never_burns"]


# ---------------------------------------------------------------- Q4 face vs arm
def test_q4_asked_when_tans_easily():
    a = {"skin_depth": "tan", "foundation_range": "light", "sun_reaction": "never_burns"}
    assert qid(a) == "face_vs_arm"


def test_q4_skipped_when_burns_and_nothing_conflicts():
    a = {"skin_depth": "fair", "foundation_range": "light", "sun_reaction": "always_burns"}
    assert qid(a) == "undertone_cast"


def test_q4_asked_when_sun_reaction_conflicts_with_depth():
    a = {"skin_depth": "fair", "foundation_range": "light", "sun_reaction": "sometimes_burns"}
    assert qid(a) == "face_vs_arm"


def test_q4_asked_when_foundation_conflicts_with_depth():
    a = {"skin_depth": "medium", "foundation_range": "lightest", "sun_reaction": "sometimes_burns"}
    assert qid(a) == "face_vs_arm"


# ---------------------------------------------------------------- Q5, Q6
def test_undertone_images_follow_depth():
    a = {"skin_depth": "deep", "foundation_range": "deep"}
    assert nxt(a)["options"][0]["image"] == "/static/img/undertone/deep_warm.jpg"


def test_q6_skipped_when_q5_is_clear_asked_when_neutral_or_olive():
    base = {"skin_depth": "medium", "foundation_range": "medium"}
    assert qid({**base, "undertone_cast": "warm"}) == "vein_color"
    assert qid({**base, "undertone_cast": "cool"}) == "vein_color"
    assert qid({**base, "undertone_cast": "neutral"}) == "white_vs_cream"
    assert qid({**base, "undertone_cast": "olive"}) == "white_vs_cream"


# ---------------------------------------------------------------- Q9 wording
EXTRA = {"vein_color": "unsure", "skin_type": "unsure", "shade_problem": "none"}
BASE9 = {**EXTRA, "skin_depth": "medium", "foundation_range": "medium", "lighting": "daylight",
         "coverage_finish": "natural_satin"}


def descs(extra):
    return {o["value"]: o["desc"] for o in nxt({**BASE9, **extra})["options"]}


def test_q9_wording_follows_undertone_and_depth():
    warm_light = descs({"undertone_cast": "warm"})
    assert "peach" in warm_light["everyday_nude"].lower()
    warm_deep = descs({"undertone_cast": "warm", "skin_depth": "deep", "foundation_range": "deep"})
    assert "caramel" in warm_deep["everyday_nude"].lower()
    cool_light = descs({"undertone_cast": "cool"})
    assert cool_light["rosy_berry"] != warm_light["rosy_berry"]


def test_q9_uses_q6_when_q5_is_neutral():
    a = descs({"undertone_cast": "neutral", "white_vs_cream": "warm"})
    assert a == descs({"undertone_cast": "warm"})
    b = descs({"undertone_cast": "neutral", "white_vs_cream": "neutral"})
    assert b != a


def test_q9_has_three_moods_with_text():
    d = descs({"undertone_cast": "olive", "white_vs_cream": "cool"})
    assert set(d) == {"everyday_nude", "rosy_berry", "bold_statement"} and all(d.values())


# ---------------------------------------------------------------- Q10 hint
def test_q10_hint_uses_all_earlier_answers():
    a = {**BASE9, "undertone_cast": "warm", "lipstick_vibe": "rosy_berry", "lighting": "indoor",
         "skin_depth": "deep", "foundation_range": "deep"}
    hint = nxt(a)["hint"]
    assert hint.startswith("Optional.")
    assert "ashy" in hint            # deeper skin
    assert "orange" in hint          # warm undertone
    assert "indoor" in hint          # lighting
    daylight = nxt({**a, "lighting": "daylight"})["hint"]
    assert "indoor" not in daylight and "memory" not in daylight


# ---------------------------------------------------------------- whole quiz
def test_progress_total_never_grows():
    """Walking forward, the estimated total may shrink but must never grow."""
    rng = random.Random(7)
    for _ in range(300):
        answers, last_total = {}, None
        for _ in range(20):
            r = get_next_question(answers)
            if r["done"]:
                break
            if last_total is not None:
                assert r["total"] <= last_total
            last_total = r["total"]
            q = r["question"]
            answers[q["id"]] = "" if q["layout"] == "textarea" else rng.choice(q["options"])["value"]


def test_every_random_path_ends_and_never_shows_an_empty_question():
    rng = random.Random(1)
    for _ in range(3000):
        answers = {}
        for _ in range(20):
            r = get_next_question(answers)
            if r["done"]:
                break
            q = r["question"]
            if q["layout"] == "textarea":
                answers[q["id"]] = ""
            else:
                assert len(q["options"]) >= 2, (q["id"], answers)
                assert all(o["label"] for o in q["options"])
                answers[q["id"]] = rng.choice(q["options"])["value"]
        else:
            raise AssertionError(f"quiz never finished: {answers}")
        assert len(answers) <= 14


def test_skipped_questions_are_left_out_not_invented():
    a = {"skin_depth": "medium", "foundation_range": "medium", "undertone_cast": "warm",
         "vein_color": "warm", "shade_problem": "none", "skin_type": "normal",
         "lighting": "daylight", "coverage_finish": "natural_satin",
         "lipstick_vibe": "everyday_nude", "user_notes": ""}
    assert get_next_question(a) == {"done": True}
    assert "sun_reaction" not in a and "face_vs_arm" not in a and "white_vs_cream" not in a


def test_new_answers_change_the_match():
    base = dict(skin_depth="medium", undertone_cast="neutral")
    plain = diagnose_skin_profile(QuizAnswers(**base))
    changed = diagnose_skin_profile(QuizAnswers(**base, shade_problem="too_dark", vein_color="warm"))
    assert changed["lightness"] > plain["lightness"]