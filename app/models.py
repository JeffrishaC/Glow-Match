from typing import List, Literal, Optional
from pydantic import BaseModel, Field


SkinDepth = Literal["fair", "light", "medium", "tan", "deep"]
VeinColor = Literal["blue_purple", "green_olive", "mixed"]
JewelryPref = Literal["silver", "gold", "both"]
SunReaction = Literal["burns_easily", "tans_easily", "burns_then_tans"]
NaturalCast = Literal["pink_rosy", "golden_peach", "olive_muted", "balanced_neutral"]
CoverageFinish = Literal["sheer_dewy", "natural_satin", "full_matte"]
LipstickVibe = Literal["everyday_nude", "rosy_berry", "bold_statement"]


class QuizAnswers(BaseModel):
    skin_depth: SkinDepth
    vein_color: VeinColor
    jewelry_preference: JewelryPref
    sun_reaction: SunReaction
    natural_cast: NaturalCast
    coverage_finish: CoverageFinish = "natural_satin"
    lipstick_vibe: LipstickVibe = "everyday_nude"
    user_notes: Optional[str] = Field(default="", max_length=400)


class ShadeOption(BaseModel):
    colour_name: str
    hex_value: str
    match_score: int


class ProductRecommendation(BaseModel):
    id: str
    brand: str
    name: str
    category: str
    product_type: str
    price_display: str
    description: str
    tags: List[str]
    product_undertone: str
    best_shade: ShadeOption
    alternate_shades: List[ShadeOption]
    match_score: int
    why_it_fits: str


class SkinProfile(BaseModel):
    skin_depth: str
    skin_depth_label: str
    undertone: str
    undertone_nuance: str
    confidence: int
    reference_hex: str
    summary: str
    trait_badges: List[str]


class MatchResponse(BaseModel):
    profile: SkinProfile
    foundations: List[ProductRecommendation]
    concealers: List[ProductRecommendation]
    lipsticks: List[ProductRecommendation]
    routine_tips: List[str]
    llm_powered: bool
    llm_model: Optional[str] = None
