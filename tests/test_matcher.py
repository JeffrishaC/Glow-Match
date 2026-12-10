from collections import Counter

from app.models import QuizAnswers
from app.services.dataset_loader import load_catalog
from app.services.matcher import (
    SKIN_REFERENCE_HEX,
    hex_to_lab,
    match_all_categories,
)


def test_match_all_categories_returns_top_three_with_brand_variety():
    catalog = load_catalog()
    answers = QuizAnswers(
        skin_depth="medium",
        foundation_range="medium",
        undertone_cast="warm",
        vein_color="warm",
        shade_problem="none",
        skin_type="normal",
        lighting="daylight",
        coverage_finish="natural_satin",
        lipstick_vibe="everyday_nude",
    )

    profile, foundations, concealers, lipsticks = match_all_categories(catalog, answers)

    assert profile.skin_depth == "medium"
    assert profile.undertone == "warm"
    for group in (foundations, concealers, lipsticks):
        assert len(group) == 3
        brand_counts = Counter(item.brand for item in group)
        assert all(count <= 2 for count in brand_counts.values())
        for item in group:
            assert item.best_shade.colour_name
            assert item.best_shade.hex_value.startswith("#")
            assert 60 <= item.match_score <= 99


def test_olive_undertone_uses_dedicated_olive_reference_hex():
    catalog = load_catalog()
    answers = QuizAnswers(
        skin_depth="medium",
        foundation_range="medium",
        undertone_cast="olive",
        white_vs_cream="neutral",
        vein_color="neutral",
        shade_problem="none",
        skin_type="normal",
        lighting="daylight",
        coverage_finish="full_matte",
        lipstick_vibe="everyday_nude",
    )

    profile, foundations, concealers, _ = match_all_categories(catalog, answers)

    assert "Olive" in profile.undertone_nuance
    assert profile.reference_hex == SKIN_REFERENCE_HEX["medium"]["olive"]
    assert profile.reference_hex != SKIN_REFERENCE_HEX["medium"]["neutral"]
    assert profile.reference_hex != SKIN_REFERENCE_HEX["medium"]["warm"]
    assert len(foundations) == 3 and len(concealers) == 3


def test_concealer_targets_brighter_shade_than_foundation():
    catalog = load_catalog()
    answers = QuizAnswers(
        skin_depth="tan",
        foundation_range="medium_deep",
        undertone_cast="warm",
        vein_color="warm",
        shade_problem="none",
        skin_type="combination",
        lighting="daylight",
        coverage_finish="natural_satin",
        lipstick_vibe="everyday_nude",
    )

    profile, foundations, concealers, _ = match_all_categories(catalog, answers)

    avg_foundation_l = sum(hex_to_lab(p.best_shade.hex_value)[0] for p in foundations) / len(foundations)
    avg_concealer_l = sum(hex_to_lab(p.best_shade.hex_value)[0] for p in concealers) / len(concealers)

    assert profile.skin_depth == "tan"
    assert avg_concealer_l > avg_foundation_l


def test_lipstick_vibe_changes_recommendations_and_filters_novelty():
    catalog = load_catalog()
    base = dict(
        skin_depth="brown",
        foundation_range="deep",
        undertone_cast="warm",
        vein_color="warm",
        shade_problem="none",
        skin_type="normal",
        lighting="daylight",
        coverage_finish="natural_satin",
    )

    _, _, _, nude_lips = match_all_categories(catalog, QuizAnswers(**base, lipstick_vibe="everyday_nude"))
    _, _, _, bold_lips = match_all_categories(catalog, QuizAnswers(**base, lipstick_vibe="bold_statement"))

    nude_top = [(p.id, p.best_shade.colour_name) for p in nude_lips]
    bold_top = [(p.id, p.best_shade.colour_name) for p in bold_lips]
    assert nude_top != bold_top

    for item in nude_lips + bold_lips:
        lower_name = item.best_shade.colour_name.lower()
        assert not any(bad in lower_name for bad in ("blue", "green", "black", "white", "grey", "gray"))