from __future__ import annotations

import re

from pydantic import BaseModel, EmailStr, field_validator


PHONE_RE = re.compile(r"^[0-9+\-\s()]{7,20}$")


class RegistrationIn(BaseModel):
    full_name: str
    email: EmailStr
    organization: str
    contact_number: str

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        clean = value.strip()
        if not (2 <= len(clean) <= 100):
            raise ValueError("Full Name must be 2 to 100 characters.")
        return clean

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("organization")
    @classmethod
    def validate_organization(cls, value: str) -> str:
        clean = value.strip()
        if not (1 <= len(clean) <= 120):
            raise ValueError("Organization is required (max 120 characters).")
        return clean

    @field_validator("contact_number")
    @classmethod
    def validate_contact_number(cls, value: str) -> str:
        clean = value.strip()
        if not PHONE_RE.fullmatch(clean):
            raise ValueError(
                "Contact Number must be 7 to 20 characters using digits, spaces, +, -, or parentheses."
            )
        return clean
