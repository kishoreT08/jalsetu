"""
Input Validation & Sanitization Utilities for JalSetu.
Enforces Indian phone standards, Karasangal GP house ID formats,
geographical coordinate bounds, and XSS sanitization.
"""

import re
import html
from typing import Optional

# 10-digit Indian Mobile regex (starts with 6, 7, 8, or 9, optional +91 prefix)
INDIAN_PHONE_REGEX = re.compile(r"^(?:\+91[\-\s]?)?[6-9]\d{9}$")

# Multi-GP House ID format: {GPCODE}-W01-H001 (supports legacy KAR- prefix as well)
HOUSE_ID_REGEX = re.compile(r"^[A-Z0-9]{2,12}-W\d{2}-H\d{3}$", re.IGNORECASE)

# Dangerous HTML/Script pattern for XSS prevention
XSS_PATTERNS = [
    re.compile(r"<\s*script[^>]*>.*?<\s*/\s*script\s*>", re.IGNORECASE | re.DOTALL),
    re.compile(r"<\s*iframe[^>]*>.*?<\s*/\s*iframe\s*>", re.IGNORECASE | re.DOTALL),
    re.compile(r"javascript\s*:", re.IGNORECASE),
    re.compile(r"onload\s*=", re.IGNORECASE),
    re.compile(r"onerror\s*=", re.IGNORECASE),
]

def sanitize_text(text: Optional[str]) -> str:
    """
    Strips harmful HTML and Javascript tags while preserving standard multilingual text.
    """
    if not text:
        return ""
    cleaned = text
    for pattern in XSS_PATTERNS:
        cleaned = pattern.sub("", cleaned)
    # Escape HTML special chars to prevent injection
    return html.escape(cleaned.strip())

def validate_phone(phone: str) -> bool:
    """
    Validates standard 10-digit Indian mobile number format.
    """
    if not phone:
        return False
    return bool(INDIAN_PHONE_REGEX.match(phone.strip()))

def validate_house_id(house_id: str) -> bool:
    """
    Validates multi-GP House ID format ({GPCODE}-WXX-HYYY, including legacy KAR- IDs).
    """
    if not house_id:
        return False
    return bool(HOUSE_ID_REGEX.match(house_id.strip()))

def validate_coordinates(lat: Optional[float], lon: Optional[float]) -> bool:
    """
    Validates that GPS coordinates fall within India geographic bounds
    (Lat: 6.0 to 37.5 N, Lon: 68.0 to 97.5 E).
    """
    if lat is None or lon is None:
        return True
    return 6.0 <= lat <= 37.5 and 68.0 <= lon <= 97.5
