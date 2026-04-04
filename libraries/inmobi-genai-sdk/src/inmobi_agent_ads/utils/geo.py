"""Geo helpers for regulatory compliance flags (GDPR, DPDP)."""

from __future__ import annotations

from typing import Optional

# EEA countries (ISO 3166-1 alpha-3) – EU 27 + Iceland, Liechtenstein, Norway
_EEA_COUNTRIES: frozenset[str] = frozenset({
    "AUT", "BEL", "BGR", "HRV", "CYP", "CZE", "DNK", "EST", "FIN", "FRA",
    "DEU", "GRC", "HUN", "IRL", "ITA", "LVA", "LTU", "LUX", "MLT", "NLD",
    "POL", "PRT", "ROU", "SVK", "SVN", "ESP", "SWE",
    "ISL", "LIE", "NOR",
    # UK is post-Brexit but still UK GDPR – include for safety
    "GBR",
})


def is_eea(country_code: Optional[str]) -> bool:
    """Return True if *country_code* (alpha-3) is in the EEA / UK."""
    if not country_code:
        return False
    return country_code.upper() in _EEA_COUNTRIES


def is_india(country_code: Optional[str]) -> bool:
    """Return True if *country_code* (alpha-3) is India."""
    if not country_code:
        return False
    return country_code.upper() == "IND"


def gdpr_flag(country_code: Optional[str]) -> int:
    """Dynamic GDPR flag: 1 if EEA/UK, 0 otherwise."""
    return 1 if is_eea(country_code) else 0


def dpdp_flag(country_code: Optional[str]) -> int:
    """India DPDP Act flag: 1 if India, 0 otherwise."""
    return 1 if is_india(country_code) else 0
