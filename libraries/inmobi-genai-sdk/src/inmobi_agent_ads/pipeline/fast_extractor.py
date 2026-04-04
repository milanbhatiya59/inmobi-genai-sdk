"""Fast regex/keyword-based signal extractor.

Extracts targeting signals from text using pattern matching and keyword
dictionaries. Runs in sub-millisecond time with zero network calls.
Returns an ExtractionResult with a confidence score indicating whether
the result is reliable enough to skip the Ollama LLM call.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from inmobi_agent_ads.models import ExtractionResult

# ── Budget patterns ──────────────────────────────────────────────────

_BUDGET_PATTERNS = [
    re.compile(
        r"(?:under|below|less\s+than|max(?:imum)?|up\s+to|within|budget\s+(?:of|is)?)\s*"
        r"(?:rs\.?|inr|₹|\$|usd|eur|€|£)?\s*[\d,]+",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:rs\.?|inr|₹|\$|usd|eur|€|£)\s*[\d,]+\s*"
        r"(?:per\s+night|per\s+day|a\s+night|total|budget)?",
        re.IGNORECASE,
    ),
    re.compile(
        r"[\d,]+\s*(?:rs|inr|rupees|dollars|usd|euros?|pounds?)\b",
        re.IGNORECASE,
    ),
]

# ── Date/time patterns ───────────────────────────────────────────────

_DATE_PATTERNS = [
    re.compile(
        r"\b(?:this|next|coming|upcoming)\s+"
        r"(?:weekend|week|month|friday|saturday|sunday|monday|tuesday|wednesday|thursday)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
        r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
        r"\s+\d{1,2}",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b",
    ),
    re.compile(
        r"\b(?:tonight|tomorrow|today)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bfor\s+\d+\s+(?:days?|nights?|weeks?)\b",
        re.IGNORECASE,
    ),
]

# ── Geo patterns ─────────────────────────────────────────────────────

_POPULAR_CITIES = {
    "goa", "mumbai", "delhi", "bangalore", "bengaluru", "hyderabad",
    "chennai", "kolkata", "jaipur", "udaipur", "shimla", "manali",
    "rishikesh", "varanasi", "kochi", "ooty", "darjeeling", "agra",
    "paris", "london", "new york", "tokyo", "dubai", "singapore",
    "bangkok", "bali", "phuket", "rome", "barcelona", "amsterdam",
    "berlin", "sydney", "los angeles", "san francisco", "hawaii",
    "maldives", "sri lanka", "nepal", "thailand", "vietnam",
    "prague", "vienna", "zurich", "istanbul", "cairo", "cape town",
    "toronto", "vancouver", "melbourne", "hong kong", "seoul",
}

_GEO_PREP = re.compile(
    r"\b(?:in|to|at|near|around|visit(?:ing)?|going\s+to|fly(?:ing)?\s+to|trip\s+to)\s+"
    r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
)

_COUNTRY_CODES = {
    "india": "IND", "usa": "USA", "uk": "GBR", "france": "FRA",
    "japan": "JPN", "uae": "ARE", "singapore": "SGP", "thailand": "THA",
    "indonesia": "IDN", "italy": "ITA", "spain": "ESP", "germany": "DEU",
    "australia": "AUS", "canada": "CAN", "maldives": "MDV",
    "sri lanka": "LKA", "nepal": "NPL", "vietnam": "VNM",
    "egypt": "EGY", "south africa": "ZAF", "turkey": "TUR",
}

_CITY_TO_COUNTRY = {
    "goa": "IND", "mumbai": "IND", "delhi": "IND", "bangalore": "IND",
    "bengaluru": "IND", "hyderabad": "IND", "chennai": "IND",
    "kolkata": "IND", "jaipur": "IND", "udaipur": "IND",
    "shimla": "IND", "manali": "IND", "rishikesh": "IND",
    "varanasi": "IND", "kochi": "IND", "ooty": "IND",
    "darjeeling": "IND", "agra": "IND",
    "paris": "FRA", "london": "GBR", "new york": "USA",
    "tokyo": "JPN", "dubai": "ARE", "singapore": "SGP",
    "bangkok": "THA", "bali": "IDN", "phuket": "THA",
    "rome": "ITA", "barcelona": "ESP", "amsterdam": "NLD",
    "berlin": "DEU", "sydney": "AUS", "los angeles": "USA",
    "san francisco": "USA", "hawaii": "USA", "maldives": "MDV",
    "prague": "CZE", "vienna": "AUT", "zurich": "CHE",
    "istanbul": "TUR", "cairo": "EGY", "cape town": "ZAF",
    "toronto": "CAN", "vancouver": "CAN", "melbourne": "AUS",
    "hong kong": "HKG", "seoul": "KOR",
}

# ── Category keyword dictionaries ────────────────────────────────────

_CATEGORY_KEYWORDS: dict[str, tuple[str, list[str]]] = {
    "IAB20": ("travel", [
        "hotel", "hotels", "resort", "resorts", "flight", "flights",
        "travel", "trip", "vacation", "holiday", "booking", "book",
        "stay", "accommodation", "airbnb", "hostel", "motel",
        "beach", "mountain", "trekking", "safari", "cruise",
        "airline", "airport", "passport", "visa", "tour",
        "sightseeing", "backpacking", "itinerary", "destination",
    ]),
    "IAB22": ("shopping", [
        "buy", "purchase", "order", "shop", "shopping", "deal",
        "discount", "sale", "price", "cheap", "affordable",
        "product", "brand", "store", "amazon", "flipkart",
        "delivery", "shipping", "cart", "checkout", "coupon",
    ]),
    "IAB8": ("food", [
        "restaurant", "food", "dining", "eat", "meal", "cuisine",
        "recipe", "cook", "chef", "menu", "delivery", "zomato",
        "swiggy", "cafe", "bar", "pub", "brunch", "lunch", "dinner",
        "breakfast", "snack", "dessert", "pizza", "burger", "sushi",
    ]),
    "IAB2": ("automotive", [
        "car", "cars", "vehicle", "suv", "sedan", "truck",
        "bike", "motorcycle", "scooter", "electric vehicle", "ev",
        "test drive", "dealership", "mileage", "fuel", "petrol",
    ]),
    "IAB21": ("real_estate", [
        "apartment", "flat", "house", "villa", "property",
        "rent", "lease", "mortgage", "real estate", "plot",
        "bhk", "bedroom", "sq ft", "square feet", "builder",
    ]),
    "IAB19": ("technology", [
        "laptop", "phone", "smartphone", "tablet", "gadget",
        "software", "app", "tech", "computer", "monitor",
        "headphone", "speaker", "camera", "drone", "smart watch",
    ]),
    "IAB7": ("health", [
        "doctor", "hospital", "clinic", "health", "fitness",
        "gym", "yoga", "medicine", "therapy", "wellness",
        "diet", "nutrition", "supplement", "vitamin", "exercise",
    ]),
}

# ── Preference / specificity signals ─────────────────────────────────

_PREFERENCE_PATTERNS = [
    re.compile(r"\b(?:with|including|preferably|must\s+have|need)\s+\w+", re.IGNORECASE),
    re.compile(r"\b\d+\s+(?:adults?|children|kids|people|persons?|guests?|rooms?)\b", re.IGNORECASE),
    re.compile(r"\b(?:pool|wifi|breakfast|parking|spa|gym|balcony|view|kitchen)\b", re.IGNORECASE),
    re.compile(r"\b(?:luxury|budget|mid-?range|premium|economy|5[\s-]?star|4[\s-]?star|3[\s-]?star)\b", re.IGNORECASE),
]


@dataclass
class FastExtractionResult:
    """Wrapper around ExtractionResult with a confidence score."""
    result: ExtractionResult
    confidence: float = 0.0
    signals_found: list[str] = field(default_factory=list)


def _detect_geo(text: str) -> tuple[Optional[str], Optional[str]]:
    """Extract city and country from text."""
    text_lower = text.lower()

    for city in _POPULAR_CITIES:
        if city in text_lower:
            country = _CITY_TO_COUNTRY.get(city)
            return city.title(), country

    m = _GEO_PREP.search(text)
    if m:
        candidate = m.group(1).lower()
        if candidate in _POPULAR_CITIES:
            country = _CITY_TO_COUNTRY.get(candidate)
            return candidate.title(), country
        for c_name, c_code in _COUNTRY_CODES.items():
            if c_name in candidate:
                return None, c_code

    for c_name, c_code in _COUNTRY_CODES.items():
        if c_name in text_lower:
            return None, c_code

    return None, None


def _detect_category(text: str) -> tuple[str, list[str]]:
    """Detect the best-matching IAB category and extract keywords."""
    text_lower = text.lower()
    best_iab = "IAB24"
    best_score = 0
    matched_keywords: list[str] = []

    for iab_code, (_name, keywords) in _CATEGORY_KEYWORDS.items():
        hits = [kw for kw in keywords if kw in text_lower]
        if len(hits) > best_score:
            best_score = len(hits)
            best_iab = iab_code
            matched_keywords = hits

    return best_iab, matched_keywords[:5]


def _compute_intent_score(has_budget: bool, has_date: bool, has_geo: bool, preference_count: int, keyword_count: int) -> tuple[int, str]:
    """Heuristic intent scoring based on signal presence."""
    score = 0
    if keyword_count > 0:
        score += 15
    if has_geo:
        score += 20
    if has_date:
        score += 20
    if has_budget:
        score += 25
    score += min(preference_count * 5, 20)

    if score >= 80:
        intent_type = "purchase"
    elif score >= 50:
        intent_type = "comparison"
    elif score >= 25:
        intent_type = "research"
    else:
        intent_type = "none"

    return min(score, 100), intent_type


def fast_extract(text: str) -> FastExtractionResult:
    """Extract signals using regex and keyword matching.

    Returns a ``FastExtractionResult`` with a confidence score.
    Confidence >= 0.7 means the result is reliable enough to skip Ollama.
    """
    signals: list[str] = []

    has_budget = any(p.search(text) for p in _BUDGET_PATTERNS)
    if has_budget:
        signals.append("budget")

    has_date = any(p.search(text) for p in _DATE_PATTERNS)
    if has_date:
        signals.append("date")

    geo_city, geo_country = _detect_geo(text)
    has_geo = bool(geo_city or geo_country)
    if has_geo:
        signals.append("geo")

    iab_category, keywords = _detect_category(text)
    if keywords:
        signals.append("category")

    preference_count = sum(1 for p in _PREFERENCE_PATTERNS if p.search(text))
    if preference_count > 0:
        signals.append("preferences")

    intent_score, intent_type = _compute_intent_score(
        has_budget, has_date, has_geo, preference_count, len(keywords),
    )

    confidence = len(signals) / 5.0
    if has_budget and has_geo:
        confidence = max(confidence, 0.6)
    if has_budget and has_geo and has_date:
        confidence = max(confidence, 0.8)
    if has_budget and has_geo and has_date and preference_count >= 2:
        confidence = min(confidence + 0.1, 1.0)

    extraction = ExtractionResult(
        keywords=keywords if keywords else [text.split()[0]] if text.strip() else [],
        iab_category=iab_category,
        intent_score=intent_score,
        intent_type=intent_type,
        geo_city=geo_city,
        geo_country=geo_country,
        audience_signals=", ".join(signals) if signals else "",
    )

    return FastExtractionResult(
        result=extraction,
        confidence=confidence,
        signals_found=signals,
    )
