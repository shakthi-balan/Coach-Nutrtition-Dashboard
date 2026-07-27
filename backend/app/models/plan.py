from __future__ import annotations

"""NutritionPlan ORM model.

Every generation creates a new row — plans are never overwritten. This gives us
a full history automatically from M3 onward.
"""

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class NutritionPlan(Base):
    __tablename__ = "nutrition_plans"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id"), nullable=False, index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    week_no: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    cal_target: Mapped[float] = mapped_column(Float, nullable=False)
    protein_g: Mapped[float] = mapped_column(Float, nullable=False)
    carb_g: Mapped[float] = mapped_column(Float, nullable=False)
    fat_g: Mapped[float] = mapped_column(Float, nullable=False)
    plan_text: Mapped[str] = mapped_column(Text, nullable=False)
    # Structured form of the same plan (meals/items/macros, supplements, health
    # advisory) — the single source of truth the Excel export reads from, so
    # the spreadsheet can never lose data a text/regex re-parse would drop.
    plan_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    input_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    model_used: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
