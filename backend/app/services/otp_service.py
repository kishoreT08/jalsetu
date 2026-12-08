"""
Phone OTP Verification Service with Pluggable Provider Interface (Phase M3).

Guarantees:
1. All OTPs are hashed with SHA-256 before persistence (never stored in plaintext).
2. StubOTPProvider implements the provider contract for local/test verification.
3. Supports GP registration phone verification with expiry & attempt limits.
"""

from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
import hashlib
import re
import secrets
from typing import Any, Dict, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.models import OtpVerification

PHONE_RE = re.compile(r"^[6-9]\d{9}$")


def normalize_phone(phone: str) -> str:
    digits = re.sub(r"\D+", "", phone or "")
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    if not PHONE_RE.match(digits):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enter a valid 10-digit Indian mobile number (starting with 6-9).",
        )
    return digits


def _hash_otp(phone: str, code: str) -> str:
    return hashlib.sha256(f"{phone}:{code}:{settings.SECRET_KEY}".encode("utf-8")).hexdigest()


class OTPProvider(ABC):
    """Abstract SMS/Voice OTP delivery interface."""

    name: str = "abstract"

    @abstractmethod
    def send_otp(self, phone: str, otp_code: str, purpose: str) -> Dict[str, Any]:
        """Dispatches OTP to the phone number and returns provider receipt metadata."""
        raise NotImplementedError


class StubOTPProvider(OTPProvider):
    """Development/testing stub provider that avoids external SMS charges."""

    name: str = "stub"

    def send_otp(self, phone: str, otp_code: str, purpose: str) -> Dict[str, Any]:
        return {
            "provider": self.name,
            "delivered": True,
            "masked_phone": f"******{phone[-4:]}",
            "dev_otp_hint": otp_code,
            "purpose": purpose,
        }


def get_otp_provider() -> OTPProvider:
    if (settings.OTP_PROVIDER or "stub").lower() == "stub":
        return StubOTPProvider()
    # Future MSG91 / NIC Sandes / Twilio adapters plug in here cleanly
    return StubOTPProvider()


def create_otp_challenge(db: Session, phone: str, purpose: str = "gp_registration") -> Dict[str, Any]:
    clean_phone = normalize_phone(phone)
    provider = get_otp_provider()

    if provider.name == "stub":
        # Generate deterministic-safe 6-digit random OTP (e.g., 6 digits >= 100000)
        otp_code = f"{100000 + secrets.randbelow(900000)}"
    else:
        otp_code = f"{100000 + secrets.randbelow(900000)}"

    expires_at = datetime.now(timezone.utc) + timedelta(minutes=int(settings.OTP_EXPIRY_MINUTES or 10))
    record = OtpVerification(
        phone=clean_phone,
        purpose=purpose,
        otp_code_hash=_hash_otp(clean_phone, otp_code),
        provider_name=provider.name,
        attempts=0,
        is_verified=False,
        expires_at=expires_at.replace(tzinfo=None),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    delivery = provider.send_otp(clean_phone, otp_code, purpose)
    return {
        "challenge_id": record.id,
        "phone": delivery["masked_phone"],
        "provider": delivery["provider"],
        "expires_in_minutes": settings.OTP_EXPIRY_MINUTES,
        "dev_otp": delivery.get("dev_otp_hint"),
    }


def verify_otp_challenge(
    db: Session,
    phone: str,
    otp_code: str,
    challenge_id: Optional[int] = None,
    purpose: str = "gp_registration",
) -> Dict[str, Any]:
    clean_phone = normalize_phone(phone)
    q = db.query(OtpVerification).filter(
        OtpVerification.phone == clean_phone,
        OtpVerification.purpose == purpose,
    )
    if challenge_id is not None:
        q = q.filter(OtpVerification.id == int(challenge_id))
    record = q.order_by(OtpVerification.id.desc()).first()

    if not record:
        raise HTTPException(status_code=404, detail="No active OTP challenge found for this phone number.")

    now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
    exp = record.expires_at.replace(tzinfo=None) if record.expires_at.tzinfo else record.expires_at
    if exp < now_naive:
        raise HTTPException(status_code=400, detail="OTP has expired. Please request a new OTP.")

    if record.attempts >= 5:
        raise HTTPException(status_code=429, detail="Maximum OTP attempts exceeded. Request a new OTP.")

    record.attempts += 1
    expected_hash = _hash_otp(clean_phone, (otp_code or "").strip())
    if not secrets.compare_digest(record.otp_code_hash, expected_hash):
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid OTP code. Please check and try again.")

    token = secrets.token_urlsafe(32)
    record.is_verified = True
    record.verified_token = token
    record.verified_at = now_naive
    db.commit()
    return {
        "verified": True,
        "phone": clean_phone,
        "verification_token": token,
    }


def consume_verified_phone_token(db: Session, phone: str, verification_token: str) -> str:
    clean_phone = normalize_phone(phone)
    record = (
        db.query(OtpVerification)
        .filter(
            OtpVerification.phone == clean_phone,
            OtpVerification.verified_token == (verification_token or "").strip(),
            OtpVerification.is_verified == True,
        )
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Phone number OTP verification is required before registering a Gram Panchayat.",
        )
    return clean_phone
