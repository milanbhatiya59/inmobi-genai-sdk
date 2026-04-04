"""Pool of sample native creatives for the mock SSP.

Each creative is keyed by IAB category prefix.  The auction simulator
picks the best match based on the ``site.cat`` from the bid request.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple


@dataclass
class Creative:
    iab_prefix: str
    title: str
    image_url: str
    description: str
    brand_name: str
    cta_text: str
    click_url: str
    adomain: str
    price_range: tuple[float, float]  # min/max bid price USD


CREATIVE_POOL: list[Creative] = [
    # Travel
    Creative(
        iab_prefix="IAB20",
        title="Taj Goa Resort — 20% off this weekend",
        image_url="https://cdn.example.com/creative/taj_goa.jpg",
        description="Beachside rooms from ₹14,500/night. Free breakfast for anniversary stays.",
        brand_name="Taj Hotels",
        cta_text="View offer",
        click_url="https://taj.com/goa-offer",
        adomain="taj.com",
        price_range=(3.50, 6.00),
    ),
    Creative(
        iab_prefix="IAB20",
        title="MakeMyTrip — Goa getaways from ₹8,999",
        image_url="https://cdn.example.com/creative/mmt_goa.jpg",
        description="Curated beachside properties with free cancellation.",
        brand_name="MakeMyTrip",
        cta_text="Explore deals",
        click_url="https://makemytrip.com/goa",
        adomain="makemytrip.com",
        price_range=(3.00, 5.00),
    ),
    # Also match IAB17 (sports/travel overlap)
    Creative(
        iab_prefix="IAB17",
        title="Marriott Bonvoy — Earn double points",
        image_url="https://cdn.example.com/creative/marriott.jpg",
        description="Book any Marriott property and earn 2x loyalty points this month.",
        brand_name="Marriott",
        cta_text="Book now",
        click_url="https://marriott.com/bonvoy",
        adomain="marriott.com",
        price_range=(4.00, 7.00),
    ),
    # Food & Drink
    Creative(
        iab_prefix="IAB8",
        title="Zomato Gold — 50% off dining",
        image_url="https://cdn.example.com/creative/zomato.jpg",
        description="Flat 50% off at 5000+ restaurants. First month free.",
        brand_name="Zomato",
        cta_text="Get Gold",
        click_url="https://zomato.com/gold",
        adomain="zomato.com",
        price_range=(2.50, 4.50),
    ),
    # Technology
    Creative(
        iab_prefix="IAB19",
        title="MacBook Air M4 — starting at ₹1,14,900",
        image_url="https://cdn.example.com/creative/macbook.jpg",
        description="All-day battery. Fanless design. Now with 18-hour battery life.",
        brand_name="Apple",
        cta_text="Shop now",
        click_url="https://apple.com/in/macbook-air",
        adomain="apple.com",
        price_range=(5.00, 9.00),
    ),
    # Finance
    Creative(
        iab_prefix="IAB13",
        title="HDFC SmartBuy — 10x reward points",
        image_url="https://cdn.example.com/creative/hdfc.jpg",
        description="Use your HDFC card on SmartBuy for 10x reward points on travel bookings.",
        brand_name="HDFC Bank",
        cta_text="Earn rewards",
        click_url="https://hdfcbank.com/smartbuy",
        adomain="hdfcbank.com",
        price_range=(3.00, 5.50),
    ),
    # Shopping / E-commerce
    Creative(
        iab_prefix="IAB22",
        title="Amazon Great Indian Festival — up to 70% off",
        image_url="https://cdn.example.com/creative/amazon.jpg",
        description="Deals on electronics, fashion, home & more. Limited time.",
        brand_name="Amazon",
        cta_text="Shop deals",
        click_url="https://amazon.in/sale",
        adomain="amazon.in",
        price_range=(3.50, 6.50),
    ),
    # Automotive
    Creative(
        iab_prefix="IAB2",
        title="Hyundai Creta 2025 — test drive today",
        image_url="https://cdn.example.com/creative/creta.jpg",
        description="The all-new Creta with ADAS Level 2. Book a test drive near you.",
        brand_name="Hyundai",
        cta_text="Book test drive",
        click_url="https://hyundai.co.in/creta",
        adomain="hyundai.co.in",
        price_range=(4.00, 7.50),
    ),
    # Education
    Creative(
        iab_prefix="IAB5",
        title="Coursera Plus — unlimited learning at ₹3,499/year",
        image_url="https://cdn.example.com/creative/coursera.jpg",
        description="Access 7,000+ courses from Google, IBM, and top universities.",
        brand_name="Coursera",
        cta_text="Start learning",
        click_url="https://coursera.org/plus",
        adomain="coursera.org",
        price_range=(2.00, 4.00),
    ),
    # Fallback – generic
    Creative(
        iab_prefix="IAB24",
        title="Flipkart — top deals of the day",
        image_url="https://cdn.example.com/creative/flipkart.jpg",
        description="Shop trending products with fast delivery and easy returns.",
        brand_name="Flipkart",
        cta_text="Shop now",
        click_url="https://flipkart.com/deals",
        adomain="flipkart.com",
        price_range=(2.50, 4.00),
    ),
]


def find_creative(
    iab_categories: list[str],
    badv: Optional[List[str]] = None,
) -> Optional[Creative]:
    """Find the best-matching creative for the given IAB categories.

    Tries exact prefix match first, then falls back to the generic creative.
    Excludes any creative whose adomain is in the *badv* blocklist.
    """
    blocked = {d.lower() for d in (badv or [])}

    # Try exact prefix match
    for cat in iab_categories:
        prefix = cat.split("-")[0] if "-" in cat else cat
        for creative in CREATIVE_POOL:
            if creative.iab_prefix == prefix and creative.adomain.lower() not in blocked:
                return creative

    # Fallback to generic
    for creative in CREATIVE_POOL:
        if creative.iab_prefix == "IAB24" and creative.adomain.lower() not in blocked:
            return creative

    return None
