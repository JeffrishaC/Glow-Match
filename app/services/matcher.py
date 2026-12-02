import math
from typing import Dict, List, Optional, Tuple

from app.models import (
    ProductRecommendation,
    QuizAnswers,
    ShadeOption,
    SkinProfile,
)
from app.services.dataset_loader import ProductItem, ShadeItem


# Reference sRGB hexes calibrated per skin depth & undertone
SKIN_REFERENCE_HEX: Dict[str, Dict[str, str]] = {
    "fair": {"cool": "#F5DDD3", "warm": "#F6DFC0", "neutral": "#F5DFCC"},
    "light": {"cool": "#E8C0AC", "warm": "#ECC69D", "neutral": "#EBC3A6"},
    "medium": {"cool": "#D4A08C", "warm": "#DAA776", "neutral": "#D7A482"},
    "tan": {"cool": "#B87E6B", "warm": "#C28452", "neutral": "#BD815E"},
    "deep": {"cool": "#7B4D41", "warm": "#855030", "neutral": "#7F4F39"},
}

SKIN_DEPTH_LABELS: Dict[str, str] = {
    "fair": "Fair / Porcelain",
    "light": "Light",
    "medium": "Medium",
    "tan": "Tan / Golden-Rich",
    "deep": "Deep / Rich",
}

CORRECTOR_SHADE_KEYWORDS = (
    "green",
    "lavender",
    "yellow",
    "orange",
    "blue",
    "mint",
    "lilac",
    "translucent",
    "banana",
)

NOVELTY_LIP_KEYWORDS = (
    "blue",
    "green",
    "lime",
    "pistachio",
    "earl grey",
    "black sesame",
    "coconut",
    "navy",
    "wasabi",
    "stone fox",
    "alien",
    "icebreaker",
    "white",
    "jet set",
    "denim",
    "bad seed",
    "mint",
    "citron",
    "yellow",
    "gray",
    "grey",
    "black",
    "trickery",
    "risque",
    "scandalous",
    "envy",
    "sinful",
    "cold hearted",
    "stone cold",
    "chambord",
)


def hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_lab(r: int, g: int, b: int) -> Tuple[float, float, float]:
    def linearize(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

    rl, gl, bl = linearize(r), linearize(g), linearize(b)

    # sRGB to CIE XYZ (D65)
    x = (rl * 0.4124564 + gl * 0.3575761 + bl * 0.1804375) / 0.95047
    y = (rl * 0.2126729 + gl * 0.7151522 + bl * 0.0721750) / 1.00000
    z = (rl * 0.0193339 + gl * 0.1191920 + bl * 0.9503041) / 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 0.008856 else (7.787 * t) + (16 / 116)

    fx, fy, fz = f(x), f(y), f(z)
    l_star = (116 * fy) - 16
    a_star = 500 * (fx - fy)
    b_star = 200 * (fy - fz)
    return l_star, a_star, b_star


def hex_to_lab(hex_color: str) -> Tuple[float, float, float]:
    return rgb_to_lab(*hex_to_rgb(hex_color))


def delta_e(lab1: Tuple[float, float, float], lab2: Tuple[float, float, float]) -> float:
    return math.sqrt(
        (lab1[0] - lab2[0]) ** 2
        + (lab1[1] - lab2[1]) ** 2
        + (lab1[2] - lab2[2]) ** 2
    )


def diagnose_skin_profile(
    answers: QuizAnswers,
    llm_nuance: Optional[Dict[str, object]] = None,
) -> Dict[str, object]:
    """Deterministically score quiz answers into undertone + nuance, optionally refined by LLM."""
    scores = {"cool": 0.0, "warm": 0.0, "neutral": 0.0}

    # Q2: Vein test
    if answers.vein_color == "blue_purple":
        scores["cool"] += 2.4
    elif answers.vein_color == "green_olive":
        scores["warm"] += 2.4
    else:
        scores["neutral"] += 2.2
        scores["warm"] += 0.3
        scores["cool"] += 0.3

    # Q3: Jewelry preference
    if answers.jewelry_preference == "silver":
        scores["cool"] += 1.6
    elif answers.jewelry_preference == "gold":
        scores["warm"] += 1.6
    else:
        scores["neutral"] += 1.6

    # Q4: Sun reaction
    if answers.sun_reaction == "burns_easily":
        scores["cool"] += 1.5
    elif answers.sun_reaction == "tans_easily":
        scores["warm"] += 1.5
    else:
        scores["neutral"] += 1.4

    # Q5: Natural bare-skin cast
    if answers.natural_cast == "pink_rosy":
        scores["cool"] += 2.2
    elif answers.natural_cast == "golden_peach":
        scores["warm"] += 2.2
    elif answers.natural_cast == "olive_muted":
        scores["warm"] += 1.5
        scores["neutral"] += 1.1
    else:
        scores["neutral"] += 2.2

    undertone = max(scores, key=scores.get)
    total = sum(scores.values()) or 1.0
    sorted_vals = sorted(scores.values(), reverse=True)
    margin = (sorted_vals[0] - sorted_vals[1]) / total
    confidence = int(min(97, max(72, round(74 + margin * 60))))

    # Determine undertone nuance
    if undertone == "warm":
        nuance = "Warm-Olive" if answers.natural_cast == "olive_muted" else "Warm-Golden"
    elif undertone == "cool":
        nuance = "Cool-Rosy"
    else:
        nuance = "Neutral-Olive" if answers.natural_cast == "olive_muted" else "Neutral-Balanced"

    extra_keywords: List[str] = []
    if llm_nuance:
        suggested = str(llm_nuance.get("undertone_nuance", "")).strip()
        if suggested:
            nuance = suggested
        raw_kw = llm_nuance.get("priority_keywords", [])
        if isinstance(raw_kw, list):
            extra_keywords = [str(k).lower().strip() for k in raw_kw if str(k).strip()]

    ref_hex = SKIN_REFERENCE_HEX[answers.skin_depth][undertone]
    return {
        "skin_depth": answers.skin_depth,
        "skin_depth_label": SKIN_DEPTH_LABELS[answers.skin_depth],
        "undertone": undertone,
        "undertone_nuance": nuance,
        "confidence": confidence,
        "reference_hex": ref_hex,
        "extra_keywords": extra_keywords,
    }


def _is_corrector_shade(shade_name: str, lab: Tuple[float, float, float]) -> bool:
    lower = shade_name.lower()
    if any(kw in lower for kw in CORRECTOR_SHADE_KEYWORDS):
        # Allow "warm" or "golden" foundation shades like "Golden Beige",
        # only filter pure corrector words when it's clearly non-skin-tone or exact name.
        if lower in ("green", "lavender", "yellow", "orange", "translucent", "banana", "mint green"):
            return True
        if "correct" in lower or "mint" in lower or "lavender" in lower:
            return True
    # Filter obvious green / blue / purple / pure-white pigments in Lab space
    l_star, a_star, b_star = lab
    if a_star < -5 or b_star < -4 or l_star > 96:
        return True
    return False


def _score_base_shade(
    shade: ShadeItem,
    target_lab: Tuple[float, float, float],
    undertone: str,
    nuance: str,
    is_concealer: bool,
) -> Optional[float]:
    lab = hex_to_lab(shade.hex_value)
    if _is_corrector_shade(shade.colour_name, lab):
        return None

    # Concealers work best ~3.5 L* brighter or exact match depending on preference
    adj_target = (
        min(92.0, target_lab[0] + 3.5) if is_concealer else target_lab[0],
        target_lab[1],
        target_lab[2],
    )
    dist = delta_e(lab, adj_target)
    score = max(0.0, 100.0 - dist * 2.2)

    lower_name = shade.colour_name.lower()
    # Shade-level undertone name alignment
    if undertone == "warm":
        if any(k in lower_name for k in ("warm", "golden", "honey", "peach", "caramel", "amber", "w", "yg", "y")):
            score += 4.5
        if any(k in lower_name for k in ("cool", "pink", "rosy")):
            score -= 5.0
    elif undertone == "cool":
        if any(k in lower_name for k in ("cool", "rosy", "pink", "porcelain", "petal", "p", "c")):
            score += 4.5
        if any(k in lower_name for k in ("golden", "warm", "yellow")):
            score -= 4.0
    else:
        if any(k in lower_name for k in ("neutral", "beige", "buff", "nude", "true", "balanced")):
            score += 6.0

    if "olive" in nuance.lower() and "olive" in lower_name:
        score += 8.0

    return round(min(99.0, max(10.0, score)), 2)


def _finish_alignment_bonus(
    product: ProductItem,
    coverage_finish: str,
    extra_keywords: List[str],
) -> float:
    text = f"{product.name} {product.category} {product.description}".lower()
    bonus = 0.0

    if coverage_finish == "sheer_dewy":
        if any(k in text for k in ("serum", "tint", "dewy", "lumi", "glow", "hydrat", "bb", "cc", "moisture", "stretch")):
            bonus += 9.0
        if any(k in text for k in ("full coverage", "pro-matte", "stay-matte", "matte")):
            bonus -= 3.0
    elif coverage_finish == "full_matte":
        if any(k in text for k in ("matte", "full", "coverage", "camouflage", "longwear", "24-hour", "invincible", "pro-matte", "stay-matte", "filter")):
            bonus += 9.0
        if any(k in text for k in ("sheer", "tint", "dewy")):
            bonus -= 3.0
    else:  # natural_satin
        if any(k in text for k in ("natural", "buildable", "satin", "blendable", "radiant", "smooth", "perfecting", "skin")):
            bonus += 7.0

    for kw in extra_keywords:
        if kw and kw in text:
            bonus += 3.5

    return bonus


def _rank_base_products(
    items: List[ProductItem],
    profile: Dict[str, object],
    answers: QuizAnswers,
    is_concealer: bool,
    limit: int = 3,
) -> List[ProductRecommendation]:
    target_lab = hex_to_lab(str(profile["reference_hex"]))
    undertone = str(profile["undertone"])
    nuance = str(profile["undertone_nuance"])
    extra_keywords = list(profile.get("extra_keywords", []))

    scored_products: List[Tuple[float, ProductItem, List[ShadeOption]]] = []

    for item in items:
        shade_scores: List[Tuple[float, ShadeItem]] = []
        for s in item.shades:
            sc = _score_base_shade(s, target_lab, undertone, nuance, is_concealer=is_concealer)
            if sc is not None:
                shade_scores.append((sc, s))

        if not shade_scores:
            continue

        shade_scores.sort(key=lambda pair: pair[0], reverse=True)
        best_shade_score, best_shade_item = shade_scores[0]

        product_score = best_shade_score
        # Undertone product-level fit
        if undertone == "neutral":
            # Neutral works cleanly across balanced warm & cool products, slight bump if shade itself is neutral
            if "neutral" in best_shade_item.colour_name.lower() or item.undertone == "neutral":
                product_score += 5.0
            else:
                product_score += 2.0
        elif item.undertone == undertone:
            product_score += 8.0
        elif item.undertone == "neutral":
            product_score += 4.0
        else:
            product_score -= 6.0

        product_score += _finish_alignment_bonus(item, answers.coverage_finish, extra_keywords)

        # Prefer rich shade ranges slightly for online matching confidence
        if len(item.shades) >= 8:
            product_score += 2.5

        best_opt = ShadeOption(
            colour_name=best_shade_item.colour_name,
            hex_value=best_shade_item.hex_value,
            match_score=int(round(min(99, max(50, best_shade_score)))),
        )
        alt_opts = [
            ShadeOption(
                colour_name=alt.colour_name,
                hex_value=alt.hex_value,
                match_score=int(round(min(99, max(45, alt_sc)))),
            )
            for alt_sc, alt in shade_scores[1:3]
        ]

        scored_products.append((product_score, item, [best_opt] + alt_opts))

    scored_products.sort(key=lambda x: x[0], reverse=True)

    recommendations: List[ProductRecommendation] = []
    used_brands: Dict[str, int] = {}
    for total_score, item, shades_list in scored_products:
        # Ensure brand diversity in top 3 (max 2 from same brand)
        if used_brands.get(item.brand, 0) >= 2:
            continue
        used_brands[item.brand] = used_brands.get(item.brand, 0) + 1

        recommendations.append(
            ProductRecommendation(
                id=item.id,
                brand=item.brand,
                name=item.name,
                category=item.category,
                product_type=item.product_type,
                price_display=item.price_display,
                description=item.description[:340] + ("..." if len(item.description) > 340 else ""),
                tags=item.tags,
                product_undertone=item.undertone,
                best_shade=shades_list[0],
                alternate_shades=shades_list[1:],
                match_score=int(round(min(99, max(60, total_score)))),
                why_it_fits="",
            )
        )
        if len(recommendations) >= limit:
            break

    return recommendations


def _is_wearable_lip_shade(shade_name: str, lab: Tuple[float, float, float]) -> bool:
    lower = shade_name.lower()
    if any(kw in lower for kw in NOVELTY_LIP_KEYWORDS):
        return False
    l_star, a_star, b_star = lab
    # Exclude green/blue/grey/stark-white/pitch-black costume colors
    if l_star > 90 or l_star < 12:
        return False
    if a_star < 5 or b_star < -18:
        return False
    return True


def _score_lip_shade(
    shade: ShadeItem,
    skin_depth: str,
    undertone: str,
    vibe: str,
) -> Optional[float]:
    lab = hex_to_lab(shade.hex_value)
    if not _is_wearable_lip_shade(shade.colour_name, lab):
        return None

    l_star, a_star, b_star = lab
    chroma = math.sqrt(a_star ** 2 + b_star ** 2)
    lower = shade.colour_name.lower()

    # Ideal lightness for nudes scales with skin depth so nudes don't look chalky
    nude_l_targets = {
        "fair": 64.0,
        "light": 60.0,
        "medium": 52.0,
        "tan": 45.0,
        "deep": 36.0,
    }

    score = 65.0

    # Vibe scoring
    if vibe == "everyday_nude":
        l_target = nude_l_targets[skin_depth]
        score += max(0.0, 20.0 - abs(l_star - l_target) * 0.9)
        if 14 <= chroma <= 42:
            score += 10.0
        elif chroma > 55:
            score -= 10.0
        if any(k in lower for k in ("nude", "beige", "honey", "caramel", "mocha", "chai", "rose", "blush", "taupe", "natural", "cocoa", "bare", "buff")):
            score += 6.0
    elif vibe == "rosy_berry":
        l_target = 44.0 if skin_depth in ("tan", "deep") else 52.0
        score += max(0.0, 18.0 - abs(l_star - l_target) * 0.7)
        if a_star >= 22 and b_star <= 20:
            score += 12.0
        if any(k in lower for k in ("berry", "rose", "mauve", "plum", "pink", "petal", "wine", "hibiscus", "raspberry", "fig", "blossom")):
            score += 7.0
    else:  # bold_statement
        l_target = 38.0 if skin_depth in ("tan", "deep") else 46.0
        score += max(0.0, 14.0 - abs(l_star - l_target) * 0.65)
        if chroma >= 42:
            score += 18.0
        else:
            score += max(0.0, chroma * 0.35)
        if any(k in lower for k in ("red", "crimson", "ruby", "cherry", "scarlet", "coral", "pop", "bordeaux", "garnet", "fire", "flame")):
            score += 8.0

    # Undertone harmony in CIELAB + shade naming
    if undertone == "warm":
        if b_star >= 8:
            score += 9.0
        elif b_star < -2:
            score -= 7.0
        if any(k in lower for k in ("peach", "coral", "terracotta", "warm", "caramel", "honey", "spice", "brick", "cinnamon", "chili", "copper", "melon", "tangerine")):
            score += 5.0
    elif undertone == "cool":
        if b_star <= 12 and a_star >= 15:
            score += 9.0
        elif b_star > 24:
            score -= 6.0
        if any(k in lower for k in ("berry", "plum", "mauve", "rose", "pink", "wine", "cherry", "fuchsia", "crimson", "cranberry", "ruby")):
            score += 5.0
    else:  # neutral
        if -4 <= b_star <= 20:
            score += 8.0

    return round(min(99.0, max(10.0, score)), 2)


def _rank_lipsticks(
    items: List[ProductItem],
    profile: Dict[str, object],
    answers: QuizAnswers,
    limit: int = 3,
) -> List[ProductRecommendation]:
    skin_depth = str(profile["skin_depth"])
    undertone = str(profile["undertone"])
    vibe = answers.lipstick_vibe

    scored_products: List[Tuple[float, ProductItem, List[ShadeOption]]] = []

    for item in items:
        shade_scores: List[Tuple[float, ShadeItem]] = []
        for s in item.shades:
            sc = _score_lip_shade(s, skin_depth, undertone, vibe)
            if sc is not None:
                shade_scores.append((sc, s))

        if not shade_scores:
            continue

        shade_scores.sort(key=lambda pair: pair[0], reverse=True)
        best_shade_score, best_shade_item = shade_scores[0]

        product_score = best_shade_score
        if undertone == "neutral":
            product_score += 3.0
        elif item.undertone == undertone:
            product_score += 8.0
        elif item.undertone == "neutral":
            product_score += 4.0
        else:
            product_score -= 5.0

        # Slightly prefer actual lipsticks/lip creams/stains over sheer glosses unless user picked glossy/dewy
        if item.category in ("lipstick", "liquid", "lip_stain"):
            product_score += 3.5

        best_opt = ShadeOption(
            colour_name=best_shade_item.colour_name,
            hex_value=best_shade_item.hex_value,
            match_score=int(round(min(99, max(55, best_shade_score)))),
        )
        alt_opts = [
            ShadeOption(
                colour_name=alt.colour_name,
                hex_value=alt.hex_value,
                match_score=int(round(min(99, max(50, alt_sc)))),
            )
            for alt_sc, alt in shade_scores[1:3]
        ]

        scored_products.append((product_score, item, [best_opt] + alt_opts))

    scored_products.sort(key=lambda x: x[0], reverse=True)

    recommendations: List[ProductRecommendation] = []
    used_brands: Dict[str, int] = {}
    for total_score, item, shades_list in scored_products:
        if used_brands.get(item.brand, 0) >= 2:
            continue
        used_brands[item.brand] = used_brands.get(item.brand, 0) + 1

        recommendations.append(
            ProductRecommendation(
                id=item.id,
                brand=item.brand,
                name=item.name,
                category=item.category,
                product_type=item.product_type,
                price_display=item.price_display,
                description=item.description[:340] + ("..." if len(item.description) > 340 else ""),
                tags=item.tags,
                product_undertone=item.undertone,
                best_shade=shades_list[0],
                alternate_shades=shades_list[1:],
                match_score=int(round(min(99, max(60, total_score)))),
                why_it_fits="",
            )
        )
        if len(recommendations) >= limit:
            break

    return recommendations


def match_all_categories(
    catalog: Dict[str, List[ProductItem]],
    answers: QuizAnswers,
    llm_nuance: Optional[Dict[str, object]] = None,
) -> Tuple[SkinProfile, List[ProductRecommendation], List[ProductRecommendation], List[ProductRecommendation]]:
    diagnosed = diagnose_skin_profile(answers, llm_nuance=llm_nuance)

    foundations = _rank_base_products(
        catalog["foundation"], diagnosed, answers, is_concealer=False, limit=3
    )
    concealers = _rank_base_products(
        catalog["concealer"], diagnosed, answers, is_concealer=True, limit=3
    )
    lipsticks = _rank_lipsticks(
        catalog["lipstick"], diagnosed, answers, limit=3
    )

    badges = [
        f"{diagnosed['skin_depth_label']} Depth",
        str(diagnosed["undertone_nuance"]),
        answers.coverage_finish.replace("_", " ").title(),
        answers.lipstick_vibe.replace("_", " ").title(),
    ]

    profile = SkinProfile(
        skin_depth=str(diagnosed["skin_depth"]),
        skin_depth_label=str(diagnosed["skin_depth_label"]),
        undertone=str(diagnosed["undertone"]),
        undertone_nuance=str(diagnosed["undertone_nuance"]),
        confidence=int(diagnosed["confidence"]),
        reference_hex=str(diagnosed["reference_hex"]),
        summary="",
        trait_badges=badges,
    )

    return profile, foundations, concealers, lipsticks
