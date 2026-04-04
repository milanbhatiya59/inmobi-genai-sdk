"""IAB Content Taxonomy 2.2 category mapping.

Maps human-readable blocked category names (used in SDK config) to IAB codes
for the ``bcat`` field in OpenRTB bid requests.
"""

from __future__ import annotations

# Mapping of friendly names → IAB Content Taxonomy 2.2 top-level codes.
# Developers pass friendly names like "health" in blocked_categories; the SDK
# converts them to IAB codes before sending bcat.
CATEGORY_NAME_TO_IAB: dict[str, list[str]] = {
    "arts": ["IAB1"],
    "automotive": ["IAB2"],
    "business": ["IAB3"],
    "careers": ["IAB4"],
    "education": ["IAB5"],
    "family": ["IAB6"],
    "health": ["IAB7"],
    "food": ["IAB8"],
    "hobbies": ["IAB9"],
    "home": ["IAB10"],
    "government": ["IAB11"],
    "law": ["IAB11"],
    "politics": ["IAB11"],
    "news": ["IAB12"],
    "finance": ["IAB13"],
    "personal_finance": ["IAB13"],
    "society": ["IAB14"],
    "science": ["IAB15"],
    "pets": ["IAB16"],
    "sports": ["IAB17"],
    "style": ["IAB18"],
    "fashion": ["IAB18"],
    "technology": ["IAB19"],
    "travel": ["IAB20"],
    "real_estate": ["IAB21"],
    "shopping": ["IAB22"],
    "religion": ["IAB23"],
    "uncategorized": ["IAB24"],
    "non_standard": ["IAB25"],
    "illegal": ["IAB26"],
    # Sensitive sub-categories often blocked
    "alcohol": ["IAB8-5"],
    "tobacco": ["IAB9-9"],
    "gambling": ["IAB9-7"],
    "drugs": ["IAB7-39"],
    "weapons": ["IAB26"],
    "adult": ["IAB25-3"],
    "grief": ["IAB7"],
    "mental_health": ["IAB7"],
}


def blocked_names_to_bcat(names: list[str]) -> list[str]:
    """Convert a list of friendly category names to IAB bcat codes.

    Unknown names are passed through as-is (they might already be IAB codes).
    """
    codes: list[str] = []
    for name in names:
        key = name.lower().strip().replace(" ", "_")
        if key in CATEGORY_NAME_TO_IAB:
            codes.extend(CATEGORY_NAME_TO_IAB[key])
        elif name.upper().startswith("IAB"):
            codes.append(name)
        # else: silently ignore unknown names
    # deduplicate while preserving order
    seen: set[str] = set()
    result: list[str] = []
    for c in codes:
        if c not in seen:
            seen.add(c)
            result.append(c)
    return result
