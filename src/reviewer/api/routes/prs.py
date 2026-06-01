"""API routes for processing and managing pull request reviews."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query

from reviewer.api.schemas import (
    ActionSuggestionRequest,
    PRDetailResponse,
    PRListResponse,
    PRTriggerRequest,
    ReviewCommentResponse,
    GeneratedTestResponse,
)
from reviewer.database import get_session
from reviewer.database.models import PullRequestRecord
from reviewer.database.repository import ReviewRepository
from reviewer.integrations.github_client import GitHubClient
from reviewer.agents.graph import process_pull_request
from reviewer.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()


def _pr_to_response(pr: PullRequestRecord) -> PRDetailResponse:
    """Map DB model PullRequestRecord to API detail response."""
    return PRDetailResponse(
        id=pr.id,
        repo_name=pr.repo_name,
        pr_number=pr.pr_number,
        branch_name=pr.branch_name,
        commit_sha=pr.commit_sha,
        title=pr.title,
        author=pr.author,
        status=pr.status,
        created_at=pr.created_at,
        updated_at=pr.updated_at,
        suggestions=[
            ReviewCommentResponse(
                id=s.id,
                file_path=s.file_path,
                line_number=s.line_number,
                severity=s.severity,
                violation_rule=s.violation_rule,
                description=s.description,
                target_code=s.target_code,
                suggested_code=s.suggested_code,
                status=s.status,
                feedback=s.feedback,
                created_at=s.created_at,
            )
            for s in pr.suggestions
        ],
        generated_tests=[
            GeneratedTestResponse(
                id=t.id,
                file_path=t.file_path,
                test_code=t.test_code,
                status=t.status,
                created_at=t.created_at,
            )
            for t in pr.generated_tests
        ],
    )


# ─── Webhook & Trigger Endpoints ───────────────────────────────

@router.post("/webhook/github", tags=["Integrations"])
async def github_webhook(payload: dict[str, Any], background_tasks: BackgroundTasks):
    """GitHub Webhook Receiver. Intercepts pull_request synchronizations."""
    action = payload.get("action")
    pr_data = payload.get("pull_request")
    
    if action in {"opened", "synchronize"} and pr_data:
        repo_name = payload["repository"]["full_name"]
        pr_number = pr_data["number"]
        
        logger.info("github_webhook_received", repo=repo_name, pr=pr_number, action=action)
        
        # Run graph in background task to avoid HTTP timeout (GitHub expects 200 within 10s)
        background_tasks.add_task(
            process_pull_request,
            {"repo_name": repo_name, "pr_number": pr_number}
        )
        return {"status": "processing_queued", "repo": repo_name, "pr": pr_number}
        
    return {"status": "ignored", "action": action}


@router.post("/sandbox/trigger", tags=["Sandbox"])
async def trigger_sandbox_pr(body: PRTriggerRequest, background_tasks: BackgroundTasks):
    """Manually trigger pull request audit simulation (recruiter sandbox)."""
    logger.info("sandbox_trigger_called", repo=body.repo_name, pr=body.pr_number)
    
    # Run in background to prevent client timeouts
    background_tasks.add_task(
        process_pull_request,
        {"repo_name": body.repo_name, "pr_number": body.pr_number}
    )
    return {"status": "audit_initiated", "repo": body.repo_name, "pr": body.pr_number}


# ─── Query Endpoints ──────────────────────────────────────────

@router.get("/prs", response_model=PRListResponse, tags=["Pull Requests"])
async def list_prs(
    status: str | None = Query(None, description="Filter by status"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """List all pull request audit logs."""
    async with get_session() as session:
        prs = await ReviewRepository.get_prs(session, status=status, limit=limit, offset=offset)
        total = await ReviewRepository.count_prs(session, status=status)
        mapped_prs = [_pr_to_response(pr) for pr in prs]
        
    return PRListResponse(
        pull_requests=mapped_prs,
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/prs/{pr_id}", response_model=PRDetailResponse, tags=["Pull Requests"])
async def get_pr_detail(pr_id: str):
    """Fetch details of a single pull request by ID, including code reviews."""
    async with get_session() as session:
        pr = await ReviewRepository.get_pr(session, pr_id)
        if not pr:
            raise HTTPException(status_code=404, detail="PR record not found")
        return _pr_to_response(pr)


# ─── Human-In-The-Loop Actions ────────────────────────────────

@router.post("/suggestions/{suggestion_id}/action", tags=["Human-in-the-Loop"])
async def act_on_suggestion(suggestion_id: str, body: ActionSuggestionRequest):
    """Approve or reject a specific code review suggestion."""
    async with get_session() as session:
        record = await ReviewRepository.update_suggestion_status(
            session,
            suggestion_id,
            status=body.status,
            feedback=body.feedback
        )
        if not record:
            raise HTTPException(status_code=404, detail="Suggestion not found")
        return {"status": "success", "suggestion_id": suggestion_id, "new_status": body.status}


@router.post("/tests/{test_id}/approve", tags=["Human-in-the-Loop"])
async def approve_test_suite(test_id: str):
    """Approve a generated pytest unit test file."""
    async with get_session() as session:
        record = await ReviewRepository.update_test_status(
            session,
            test_id,
            status="approved"
        )
        if not record:
            raise HTTPException(status_code=404, detail="Test record not found")
        return {"status": "success", "test_id": test_id, "new_status": "approved"}


@router.post("/prs/{pr_id}/apply", tags=["Human-in-the-Loop"])
async def apply_approved_fixes(pr_id: str):
    """Apply all approved code suggestions and write pytest files, pushing them to GitHub."""
    logger.info("apply_fixes_requested", pr_id=pr_id)
    
    async with get_session() as session:
        # Fetch PR with suggestions and tests
        pr = await ReviewRepository.get_pr(session, pr_id)
        if not pr:
            raise HTTPException(status_code=404, detail="PR record not found")
            
        approved_suggestions = [s for s in pr.suggestions if s.status == "approved"]
        approved_tests = [t for t in pr.generated_tests if t.status == "approved"]
        
        if not approved_suggestions and not approved_tests:
            return {"status": "ignored", "reason": "No approved code fixes or tests to apply"}

        github = GitHubClient()
        
        # 1. Group approved suggestions by file to apply patches sequentially
        suggestions_by_file = {}
        for sug in approved_suggestions:
            if sug.suggested_code and sug.target_code:
                suggestions_by_file.setdefault(sug.file_path, []).append(sug)
                
        # 2. Fetch original files, patch them, and commit fixes to GitHub
        commit_shas = []
        for file_path, file_sugs in suggestions_by_file.items():
            # Get original file content
            content = await github.get_file_content(pr.repo_name, pr.commit_sha, file_path)
            
            # Apply each suggestion replacement block
            patched_content = content
            for sug in file_sugs:
                # Direct string replacement of target lines
                if sug.target_code in patched_content:
                    patched_content = patched_content.replace(sug.target_code, sug.suggested_code)
                else:
                    logger.warning("target_code_not_found_in_patched_file", pr_id=pr_id, file=file_path)
            
            # Commit updated file back to the branch
            commit_sha = await github.commit_fixes(
                repo_name=pr.repo_name,
                branch_name=pr.branch_name,
                file_path=file_path,
                new_content=patched_content,
                commit_message=f"🤖 [AI Fix] Apply approved code review suggestions for {file_path}"
            )
            commit_shas.append(commit_sha)
            
            # Mark database suggestions as synced
            for sug in file_sugs:
                sug.status = "pushed"

        # 3. Commit approved generated tests directly
        for test in approved_tests:
            commit_sha = await github.commit_fixes(
                repo_name=pr.repo_name,
                branch_name=pr.branch_name,
                file_path=test.file_path,
                new_content=test.test_code,
                commit_message=f"🤖 [AI Test] Generate unit test suite for {test.file_path}"
            )
            commit_shas.append(commit_sha)
            
            # Mark database test as synced
            test.status = "pushed"
            
        # Update overall PR record status to reflect changes
        pr.status = "merged"
        pr.updated_at = datetime.now(timezone.utc)
        
    logger.info("apply_fixes_completed", pr_id=pr_id, commits_created=len(commit_shas))
    return {
        "status": "applied",
        "commits_created": len(commit_shas),
        "latest_shas": commit_shas
    }
