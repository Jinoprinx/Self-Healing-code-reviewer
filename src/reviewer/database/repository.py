"""Repository pattern for database operations."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from reviewer.database.models import (
    GeneratedTest,
    PullRequestRecord,
    ReviewSuggestion,
)
from reviewer.logging import get_logger

logger = get_logger(__name__)


class ReviewRepository:
    """Data access layer for pull requests, reviews, and test generation logs."""

    # ─── Pull Request CRUD ────────────────────────────────────────

    @staticmethod
    async def save_pr(session: AsyncSession, pr: PullRequestRecord) -> PullRequestRecord:
        """Create or update a pull request log entry."""
        existing = await session.get(PullRequestRecord, pr.id)
        if existing is not None:
            # Update values
            existing.repo_name = pr.repo_name
            existing.pr_number = pr.pr_number
            existing.branch_name = pr.branch_name
            existing.commit_sha = pr.commit_sha
            existing.title = pr.title
            existing.author = pr.author
            existing.status = pr.status
            existing.updated_at = datetime.now(timezone.utc)
            record = existing
        else:
            session.add(pr)
            record = pr
        return record

    @staticmethod
    async def get_pr(session: AsyncSession, pr_id: str) -> PullRequestRecord | None:
        """Fetch a single pull request by its unique UUID/Node ID."""
        return await session.get(PullRequestRecord, pr_id)

    @staticmethod
    async def get_pr_by_number(
        session: AsyncSession, repo_name: str, pr_number: int
    ) -> PullRequestRecord | None:
        """Fetch a pull request by repo and sequence number."""
        query = select(PullRequestRecord).where(
            PullRequestRecord.repo_name == repo_name,
            PullRequestRecord.pr_number == pr_number,
        )
        result = await session.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_prs(
        session: AsyncSession,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[PullRequestRecord]:
        """Query pull request logs with optional status filter."""
        query = select(PullRequestRecord)
        if status:
            query = query.where(PullRequestRecord.status == status)
        query = query.order_by(PullRequestRecord.created_at.desc()).limit(limit).offset(offset)
        result = await session.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def count_prs(session: AsyncSession, status: str | None = None) -> int:
        """Count total pull requests with optional status filter."""
        query = select(func.count()).select_from(PullRequestRecord)
        if status:
            query = query.where(PullRequestRecord.status == status)
        result = await session.execute(query)
        return result.scalar() or 0

    # ─── Review Suggestions CRUD ─────────────────────────────────

    @staticmethod
    async def save_suggestion(session: AsyncSession, suggestion: ReviewSuggestion) -> ReviewSuggestion:
        """Insert or update a code suggestion."""
        existing = await session.get(ReviewSuggestion, suggestion.id)
        if existing is not None:
            existing.file_path = suggestion.file_path
            existing.line_number = suggestion.line_number
            existing.severity = suggestion.severity
            existing.violation_rule = suggestion.violation_rule
            existing.description = suggestion.description
            existing.target_code = suggestion.target_code
            existing.suggested_code = suggestion.suggested_code
            existing.status = suggestion.status
            existing.feedback = suggestion.feedback
            record = existing
        else:
            session.add(suggestion)
            record = suggestion
        return record

    @staticmethod
    async def get_suggestion(session: AsyncSession, suggestion_id: str) -> ReviewSuggestion | None:
        """Fetch a single suggestion by its ID."""
        return await session.get(ReviewSuggestion, suggestion_id)

    @staticmethod
    async def get_suggestions_for_pr(session: AsyncSession, pr_id: str) -> list[ReviewSuggestion]:
        """Fetch all reviews / code suggestions linked to a PR."""
        query = select(ReviewSuggestion).where(ReviewSuggestion.pr_id == pr_id).order_by(ReviewSuggestion.file_path)
        result = await session.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def update_suggestion_status(
        session: AsyncSession, suggestion_id: str, status: str, feedback: str | None = None
    ) -> ReviewSuggestion | None:
        """Update review suggestion status and optional review feedback."""
        record = await session.get(ReviewSuggestion, suggestion_id)
        if record:
            record.status = status
            if feedback is not None:
                record.feedback = feedback
            logger.info("suggestion_status_updated", id=suggestion_id, status=status)
        return record

    # ─── Generated Tests CRUD ───────────────────────────────────

    @staticmethod
    async def save_test(session: AsyncSession, test: GeneratedTest) -> GeneratedTest:
        """Save a generated unit test file record."""
        existing = await session.get(GeneratedTest, test.id)
        if existing is not None:
            existing.file_path = test.file_path
            existing.test_code = test.test_code
            existing.status = test.status
            record = existing
        else:
            session.add(test)
            record = test
        return record

    @staticmethod
    async def get_tests_for_pr(session: AsyncSession, pr_id: str) -> list[GeneratedTest]:
        """Fetch all generated tests for a specific PR."""
        query = select(GeneratedTest).where(GeneratedTest.pr_id == pr_id).order_by(GeneratedTest.file_path)
        result = await session.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def update_test_status(session: AsyncSession, test_id: str, status: str) -> GeneratedTest | None:
        """Update test approval or sync status."""
        record = await session.get(GeneratedTest, test_id)
        if record:
            record.status = status
            logger.info("test_status_updated", id=test_id, status=status)
        return record

    # ─── Analytics Helpers ──────────────────────────────────────

    @staticmethod
    async def get_analytics_summary(session: AsyncSession) -> dict[str, Any]:
        """Compute aggregated metrics (acceptance rates, PR statuses, severities)."""
        # 1. PR status counts
        pr_query = select(PullRequestRecord.status, func.count()).group_by(PullRequestRecord.status)
        pr_res = await session.execute(pr_query)
        pr_status_counts = {status: count for status, count in pr_res.all()}

        # 2. Suggestion status counts (to calculate Acceptance Rate)
        sug_query = select(ReviewSuggestion.status, func.count()).group_by(ReviewSuggestion.status)
        sug_res = await session.execute(sug_query)
        sug_status_counts = {status: count for status, count in sug_res.all()}

        # Compute acceptance rate: approved / (approved + rejected)
        approved = sug_status_counts.get("approved", 0)
        rejected = sug_status_counts.get("rejected", 0)
        total_acted = approved + rejected
        acceptance_rate = (approved / total_acted) if total_acted > 0 else 1.0

        # 3. Severity distributions
        sev_query = select(ReviewSuggestion.severity, func.count()).group_by(ReviewSuggestion.severity)
        sev_res = await session.execute(sev_query)
        severity_counts = {sev: count for sev, count in sev_res.all()}

        # Total counts
        total_prs = sum(pr_status_counts.values())
        total_suggestions = sum(sug_status_counts.values())

        return {
            "total_prs_processed": total_prs,
            "pr_status_breakdown": pr_status_counts,
            "total_suggestions_generated": total_suggestions,
            "suggestion_status_breakdown": sug_status_counts,
            "acceptance_rate": acceptance_rate,
            "severity_breakdown": severity_counts,
            "time_saved_hours": total_prs * 0.5, # Assumes 30 mins saved per PR review
        }
