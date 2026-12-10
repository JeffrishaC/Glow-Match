from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


SkinDepth = Literal["fair", "light", "medium", "tan", "brown", "deep", "unsure"]
FoundationRange = Literal["lightest", "light", "medium", "medium_deep", "deep", "none", "unsure"]
SunReaction = Literal[
    "always_burns",
    "burns_then_tans",
    "sometimes_burns",
    "rarely_burns",
    "never_burns",
    "unsure",
]
FaceVsArm = Literal["noticeably_darker", "slightly_darker", "same", "unsure"]
UndertoneCast = Literal["warm", "cool", "neutral", "olive", "unsure"]
WhiteVsCream = Literal["warm", "cool", "neutral", "unsure"]
Lighting = Literal["daylight", "indoor", "makeup_memory"]
CoverageFinish = Literal["sheer_dewy", "natural_satin", "full_matte"]
LipstickVibe = Literal["everyday_nude", "rosy_berry", "bold_statement"]


class QuizAnswers(BaseModel):
    # Keep answers to questions that exist only in quiz.json
    model_config = ConfigDict(extra="allow")

    # Skin tone (Q1-Q4)
    skin_depth: SkinDepth = "unsure"
    foundation_range: FoundationRange = "none"
    sun_reaction: Optional[SunReaction] = None  # None = question was skipped (not the same as "unsure")
    face_vs_arm: Optional[FaceVsArm] = None  # None = skipped
    # Undertone (Q5-Q6)
    undertone_cast: UndertoneCast = "unsure"
    white_vs_cream: Optional[WhiteVsCream] = None  # None = skipped
    # Profile clarity (Q7)
    lighting: Lighting = "daylight"
    # Preferences (Step 8)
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