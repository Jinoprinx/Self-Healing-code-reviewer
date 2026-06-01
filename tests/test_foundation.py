"""Verification script for project foundation (database and vector store)."""

from __future__ import annotations

import asyncio
import os
import shutil

import pytest

from reviewer.config import get_settings
from reviewer.database import get_session, init_db
from reviewer.database.models import PullRequestRecord
from reviewer.database.repository import ReviewRepository
from reviewer.vectorstore import StyleGuideStore


@pytest.mark.asyncio
async def test_db_and_vector_foundation():
    """Verify database migrations and Chroma rules indexing."""
    # 1. Test settings configuration loading
    settings = get_settings()
    assert settings.app_mode == "demo"
    assert settings.api_port == 8001
    
    # Clean up test files if they exist
    test_db = "./reviewer_test.db"
    test_chroma = "./test_chroma_data"
    
    if os.path.exists(test_db):
        os.remove(test_db)
    if os.path.exists(test_chroma):
        shutil.rmtree(test_chroma)
        
    # Override settings for testing
    settings.database_url = f"sqlite+aiosqlite:///{test_db}"
    settings.chroma_path = test_chroma
    
    try:
        # 2. Test database migration table creation
        await init_db()
        assert os.path.exists(test_db), "Database file was not created"
        
        # 3. Verify PR insertion and query repository layer
        async with get_session() as session:
            pr = PullRequestRecord(
                id="pr-node-test-1",
                repo_name="JinoPrinx/test-repo",
                pr_number=42,
                branch_name="feature/agent-review",
                commit_sha="a1b2c3d4e5f67890",
                title="Add multi-agent review graph",
                author="JinoPrinx",
                status="pending"
            )
            saved = await ReviewRepository.save_pr(session, pr)
            assert saved.pr_number == 42
            
            # Fetch back
            fetched = await ReviewRepository.get_pr(session, "pr-node-test-1")
            assert fetched is not None
            assert fetched.title == "Add multi-agent review graph"
            
        # 4. Test Chroma DB vector initialization and seeding
        store = StyleGuideStore()
        store.seed_default_rules()
        
        rules = store.get_all_rules()
        assert len(rules) >= 5, "Fewer than 5 default rules indexed"
        
        # Perform similarity query
        matches = store.query_similar_rules("def calcVal():\n  Val = 10\n  return Val", limit=1)
        assert len(matches) > 0
        # The query should retrieve variable naming style guidelines as closest match
        assert matches[0]["rule_id"] == "pep8_naming"
        
    finally:
        # Clean up database and vector files
        if os.path.exists(test_db):
            try:
                os.remove(test_db)
            except Exception:
                pass
        if os.path.exists(test_chroma):
            try:
                shutil.rmtree(test_chroma)
            except Exception:
                pass
