import ast
import csv
import html
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional


DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "products.csv"

CSS_NAMED_COLORS = {
    "black": "#111111",
    "white": "#FFFFFF",
    "gray2": "#050505",
    "gray3": "#080808",
    "gray6": "#0F0F0F",
    "gray7": "#121212",
    "gray8": "#141414",
    "gray9": "#171717",
    "gray14": "#242424",
    "gray50": "#7F7F7F",
}

NON_FOUNDATION_KEYWORDS = (
    "setting powder",
    "finishing powder",
    "blotting powder",
    "color correcting powder",
    "primal colors",
    "foundation mixer",
    "wowder",
    "sculpting",
    "luminizer",
    "haloscope",
)

EXCLUDED_CONCEALER_NAMES = (
    "fix it colour",
    "conceal, correct, contour palette",
)


@dataclass(frozen=True)
class ShadeItem:
    colour_name: str
    hex_value: str


@dataclass(frozen=True)
class ProductItem:
    id: str
    brand: str
    name: str
    price_display: str
    description: str
    category: str
    product_type: str
    bucket: str  # "foundation" | "concealer" | "lipstick" | "other"
    tags: List[str]
    shades: List[ShadeItem]
    undertone: str


def _clean_text(text: str) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    cleaned = html.unescape(cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _format_price(price_raw: str, sign: str, currency: str) -> str:
    try:
        val = float(price_raw or 0)
    except ValueError:
        return "Price varies"
    if val <= 0:
        return "Price varies by retailer"
    symbol = sign.strip() if sign else "$"
    curr = f" {currency.strip()}" if currency else ""
    return f"{symbol}{val:.2f}{curr}"


def _normalize_hex(raw_hex: Optional[str]) -> Optional[str]:
    if not raw_hex:
        return None
    candidate = str(raw_hex).strip().split(",")[0].strip()
    lower = candidate.lower()
    if lower in CSS_NAMED_COLORS:
        return CSS_NAMED_COLORS[lower]
    if not candidate.startswith("#") and re.fullmatch(r"[0-9a-fA-F]{6}", candidate):
        candidate = "#" + candidate
    if re.fullmatch(r"#[0-9a-fA-F]{6}", candidate):
        return candidate.upper()
    if re.fullmatch(r"#[0-9a-fA-F]{3}", candidate):
        r, g, b = candidate[1], candidate[2], candidate[3]
        return f"#{r}{r}{g}{g}{b}{b}".upper()
    return None


def _parse_tags(raw_tags: str) -> List[str]:
    if not raw_tags or raw_tags.strip() in ("[]", ""):
        return []
    try:
        parsed = ast.literal_eval(raw_tags)
        if isinstance(parsed, list):
            return [str(t).strip() for t in parsed if str(t).strip()]
    except (ValueError, SyntaxError):
        pass
    return []


def _parse_shades(raw_colors: str) -> List[ShadeItem]:
    if not raw_colors or raw_colors.strip() in ("[]", ""):
        return []
    try:
        parsed = ast.literal_eval(raw_colors)
    except (ValueError, SyntaxError):
        return []

    shades: List[ShadeItem] = []
    if not isinstance(parsed, list):
        return shades

    for idx, entry in enumerate(parsed, start=1):
        if not isinstance(entry, dict):
            continue
        norm_hex = _normalize_hex(entry.get("hex_value"))
        if not norm_hex:
            continue
        raw_name = entry.get("colour_name")
        shade_name = _clean_text(str(raw_name)) if raw_name else f"Shade {idx}"
        if not shade_name or shade_name.lower() == "none":
            shade_name = f"Shade {idx}"
        shades.append(ShadeItem(colour_name=shade_name, hex_value=norm_hex))
    return shades


def _determine_bucket(name: str, category: str, product_type: str) -> str:
    lower_name = name.lower()
    lower_cat = category.lower()
    lower_type = product_type.lower()

    if lower_type == "lipstick":
        return "lipstick"

    if lower_cat == "concealer" or "concealer" in lower_name or "bb cream eyes" in lower_name:
        if any(excl in lower_name for excl in EXCLUDED_CONCEALER_NAMES):
            return "other"
        if "foundation + concealer" in lower_name:
            return "foundation"
        return "concealer"

    if lower_type == "foundation":
        if lower_cat in ("highlighter", "contour"):
            return "other"
        if any(kw in lower_name for kw in NON_FOUNDATION_KEYWORDS):
            return "other"
        return "foundation"

    return "other"


@lru_cache(maxsize=1)
def load_catalog(csv_path: Path = DATA_PATH) -> Dict[str, List[ProductItem]]:
    buckets: Dict[str, List[ProductItem]] = {
        "foundation": [],
        "concealer": [],
        "lipstick": [],
    }

    with open(csv_path, "r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            name = _clean_text(row.get("name", ""))
            brand = _clean_text(row.get("brand", "")).title()
            category = _clean_text(row.get("category", ""))
            product_type = _clean_text(row.get("product_type", ""))
            bucket = _determine_bucket(name, category, product_type)
            if bucket not in buckets:
                continue

            shades = _parse_shades(row.get("product_colors", ""))
            if not shades:
                continue

            description = _clean_text(row.get("description", ""))
            if not description:
                description = f"{brand} {name} formulated for seamless, flattering wear."

            undertone = _clean_text(row.get("undertone", "neutral")).lower()
            if undertone not in ("warm", "cool", "neutral"):
                undertone = "neutral"

            # Note: image_link, product_link, and website_link are intentionally ignored.
            item = ProductItem(
                id=str(row.get("id", "")).strip(),
                brand=brand,
                name=name,
                price_display=_format_price(
                    row.get("price", ""),
                    row.get("price_sign", ""),
                    row.get("currency", ""),
                ),
                description=description,
                category=category or product_type,
                product_type=product_type,
                bucket=bucket,
                tags=_parse_tags(row.get("tag_list", "")),
                shades=shades,
                undertone=undertone,
            )
            buckets[bucket].append(item)

    return buckets
