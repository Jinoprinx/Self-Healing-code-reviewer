"""FastAPI application for the self-healing code reviewer backend."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from reviewer.config import get_settings
from reviewer.database import close_db, init_db, get_session
from reviewer.database.models import (
    PullRequestRecord,
    ReviewSuggestion,
    GeneratedTest,
)
from reviewer.database.repository import ReviewRepository
from reviewer.logging import get_logger, setup_logging
from reviewer.vectorstore import StyleGuideStore

logger = get_logger(__name__)


async def seed_mock_pr_logs() -> None:
    """Pre-populate the database with a pending and completed code review for testing."""
    async with get_session() as session:
        # Check if logs are already seeded
        pr_count = await ReviewRepository.count_prs(session)
        if pr_count > 0:
            logger.info("sandbox_data_exists_skipping_seed")
            return
            
        logger.info("seeding_sandbox_review_logs")
        
        # 1. Seeding PR 12 (Reviewed)
        pr_12 = PullRequestRecord(
            id="pr-node-12",
            repo_name="JinoPrinx/self-healing-code-reviewer",
            pr_number=12,
            branch_name="feature/analytics-reporting",
            commit_sha="d6a3f6789e02c982b123d4567890123456789abc",
            title="Introduce analytics routes and SQL queries",
            author="junior_dev_bob",
            status="reviewed"
        )
        await ReviewRepository.save_pr(session, pr_12)
        
        # Suggestions for PR 12
        sug_1 = ReviewSuggestion(
            id="pr-node-12-sug-1",
            pr_id="pr-node-12",
            file_path="src/reviewer/utils.py",
            line_number=12,
            severity="style",
            violation_rule="pep8_naming",
            description="The function name 'parsePRDiff' violates PEP8 snake_case rules. Rename it to 'parse_pr_diff'.",
            target_code="def parsePRDiff(diff_text):",
            suggested_code="def parse_pr_diff(diff_text):",
            status="pending"
        )
        sug_2 = ReviewSuggestion(
            id="pr-node-12-sug-2",
            pr_id="pr-node-12",
            file_path="src/reviewer/database.py",
            line_number=45,
            severity="security",
            violation_rule="security_sql_injection",
            description="SQL query formatting using dynamic string concatenation represents a high risk SQL injection vulnerability. Use SQLAlchemy parametrized statements.",
            target_code="query = f\"SELECT * FROM pull_requests WHERE repo_name = '{repo_name}'\"\nresult = await session.execute(text(query))",
            suggested_code="query = select(PullRequestRecord).where(PullRequestRecord.repo_name == repo_name)\nresult = await session.execute(query)",
            status="pending"
        )
        await ReviewRepository.save_suggestion(session, sug_1)
        await ReviewRepository.save_suggestion(session, sug_2)
        
        # Generated tests for PR 12
        test_1 = GeneratedTest(
            id="pr-node-12-test-1",
            pr_id="pr-node-12",
            file_path="tests/test_utils.py",
            test_code="""import pytest
from reviewer.utils import parse_pr_diff

def test_parse_pr_diff_empty():
    \"\"\"Verify behavior on empty git diff text.\"\"\"
    result = parse_pr_diff("")
    assert len(result) == 0
""",
            status="pending"
        )
        await ReviewRepository.save_test(session, test_1)
        
        # 2. Seeding PR 8 (Accepted & Merged)
        pr_8 = PullRequestRecord(
            id="pr-node-8",
            repo_name="JinoPrinx/self-healing-code-reviewer",
            pr_number=8,
            branch_name="patch/database-cleanup",
            commit_sha="a23f456789e02c982b123d4567890123456789de",
            title="Clean up database engine connections",
            author="senior_dev_mary",
            status="merged"
        )
        await ReviewRepository.save_pr(session, pr_8)
        
        sug_3 = ReviewSuggestion(
            id="pr-node-8-sug-3",
            pr_id="pr-node-8",
            file_path="src/reviewer/database.py",
            line_number=20,
            severity="style",
            violation_rule="pep8_spacing",
            description="Indentation spacing error found. The code uses tabs instead of 4 spaces.",
            target_code="\t_engine = create_async_engine(settings.database_url)",
            suggested_code="    _engine = create_async_engine(settings.database_url)",
            status="approved"
        )
        await ReviewRepository.save_suggestion(session, sug_3)
        
        logger.info("sandbox_review_logs_seeded_successfully")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manages application startup and shutdown lifecycle hooks."""
    settings = get_settings()
    
    # 1. Setup logging
    setup_logging(log_level=settings.log_level, json_output=not settings.debug)
    logger.info("api_server_starting", mode=settings.app_mode.value)
    
    # 2. Initialize database
    await init_db()
    
    # 3. Initialize Chroma DB & Seed Guidelines
    try:
        store = StyleGuideStore()
        store.seed_default_rules()
    except Exception as e:
        logger.error("vector_guidelines_init_failed", error=str(e))
        
    # 4. Seed demo PR review log records
    if settings.is_demo:
        try:
            await seed_mock_pr_logs()
        except Exception as e:
            logger.warning("sandbox_seeding_failed", error=str(e))
            
    yield
    
    # 5. Clean up connections on shutdown
    await close_db()
    logger.info("api_server_shutdown_complete")


app = FastAPI(
    title="Self-Healing Code Reviewer API",
    description="Automated pull request review audits and pytest unit testing generation backend.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS middleware for Next.js browser cross-origin requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",      # Next.js dev server
        "http://localhost:3002",      # Alternative dashboard port
        "https://*.vercel.app",       # Vercel deployments
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── System Health Endpoint ───────────────────────────────────

@app.get("/health", tags=["System"])
async def health_check():
    """Health check monitoring endpoint."""
    settings = get_settings()
    return {
        "status": "healthy",
        "version": "1.0.0",
        "mode": settings.app_mode.value,
        "debug": settings.debug
    }


# ─── Register Routes ──────────────────────────────────────────

from reviewer.api.routes.prs import router as prs_router
from reviewer.api.routes.rules import router as rules_router
from reviewer.api.routes.analytics import router as analytics_router

app.include_router(prs_router, prefix="/api")
app.include_router(rules_router, prefix="/api")
app.include_router(analytics_router, prefix="/api")
