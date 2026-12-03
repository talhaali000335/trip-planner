import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

MAX_TRIP_DAYS = 30
PLACE_RE = re.compile(r"^[\w\s,.'()-]+$", re.UNICODE)


class TripRequest(BaseModel):
    origin: str = Field(min_length=2, max_length=80)
    destination: str = Field(min_length=2, max_length=80)
    start_date: date
    end_date: date
    flexible_days: int = Field(0, ge=0, le=7)
    budget_usd: float = Field(gt=0, le=100_000)
    travelers: int = Field(1, ge=1, le=9)
    style: Literal["cheap", "balanced", "comfort"] = "balanced"
    notes: str = Field("", max_length=500)

    @field_validator("origin", "destination")
    @classmethod
    def clean_place(cls, v: str) -> str:
        v = v.strip()
        if not PLACE_RE.match(v):
            raise ValueError("contains unsupported characters")
        return v

    @model_validator(mode="after")
    def check_dates(self):
        if self.end_date <= self.start_date:
            raise ValueError("end_date must be after start_date")
        if (self.end_date - self.start_date).days > MAX_TRIP_DAYS:
            raise ValueError(f"trip cannot exceed {MAX_TRIP_DAYS} days")
        if self.start_date < date.today():
            raise ValueError("start_date is in the past")
        return self


class Plan(BaseModel):
    """LLM output. IDs must reference tool results; never include prices."""
    flight_id: str = Field(description="id of a flight from the FLIGHTS list")
    hotel_id: str = Field(description="id of a stay from the HOTELS list")
    summary: str = Field(description="2-4 sentence overview. No currency amounts.")
    daily_plan: list[str] = Field(description="Exactly one short entry per trip day. No currency amounts.")
    cheaper_alternative_note: str = Field("", description="How to save money. No currency amounts.")
