"""API routes for dashboard analytics and performance reporting."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from reviewer.database import get_session
from reviewer.database.repository import ReviewRepository

router = APIRouter()


@router.get("/analytics", tags=["Analytics"])
async def get_dashboard_analytics() -> dict[str, Any]:
    """Retrieve summarized analytics for the review dashboard KPI metrics."""
    async with get_session() as session:
        return await ReviewRepository.get_analytics_summary(session)
