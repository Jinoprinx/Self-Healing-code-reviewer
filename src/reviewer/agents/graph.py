"""LangGraph Multi-Agent graph definition and orchestrator."""

from __future__ import annotations

import re
import time
from typing import Any

from langgraph.graph import StateGraph, END

from reviewer.agents.state import ReviewProcessingState
from reviewer.agents.auditor import audit_code_diff
from reviewer.agents.generator import generate_pytest_files
from reviewer.config import get_settings
from reviewer.database import get_session
from reviewer.database.models import (
    GeneratedTest,
    PullRequestRecord,
    ReviewSuggestion,
)
from reviewer.database.repository import ReviewRepository
from reviewer.integrations.github_client import GitHubClient
from reviewer.logging import get_logger

logger = get_logger(__name__)


def parse_diff_to_files(diff_text: str) -> list[dict[str, str]]:
    """Parse raw git diff output into individual file hunks.

    Finds blocks starting with 'diff --git' and captures the path
    and the changed hunks.
    """
    if not diff_text:
        return []

    # Split by diff header
    file_diffs = re.split(r"^diff --git ", diff_text, flags=re.MULTILINE)
    results = []

    for file_diff in file_diffs:
        if not file_diff.strip():
            continue

        # Extract file path from first line (e.g. a/src/utils.py b/src/utils.py)
        lines = file_diff.split("\n")
        first_line = lines[0]
        
        # Match 'b/file_path'
        match = re.search(r"b/([^\s]+)", first_line)
        if not match:
            continue
            
        file_path = match.group(1)
        
        # Exclude lockfiles, package files, or non-code configurations
        if any(file_path.endswith(ext) for ext in [".lock", ".json", ".md", ".yml", ".yaml"]):
            continue

        # Reconstruct the hunk body
        hunk_content = "\n".join(lines[1:])
        results.append({
            "file_path": file_path,
            "diff_hunk": hunk_content
        })

    return results


async def fetch_pr_diff_node(state: ReviewProcessingState) -> dict[str, Any]:
    """Graph node that queries GitHub for PR metadata and git diffs."""
    logger.info("fetch_diff_node_started", repo=state["repo_name"], pr=state["pr_number"])
    
    settings = get_settings()
    github = GitHubClient(settings)
    
    errors = []
    try:
        # Fetch metadata details (commit SHA, author)
        details = await github.get_pr_details(state["repo_name"], state["pr_number"])
        
        # Fetch raw diff contents
        diff_text = await github.get_pr_diff(state["repo_name"], state["pr_number"])
        
        # Split diff into chunks per file
        files_list = parse_diff_to_files(diff_text)
        
        logger.info("fetch_diff_node_success", files_found=len(files_list))
        return {
            "commit_sha": details["commit_sha"],
            "branch_name": details["branch_name"],
            "author": details["author"],
            "code_diff": diff_text,
            "files_to_review": files_list,
        }
    except Exception as e:
        logger.error("fetch_diff_node_failed", error=str(e))
        return {
            "errors": [f"Failed to fetch PR diff: {e}"],
            "files_to_review": []
        }


def route_review_decisions(state: ReviewProcessingState) -> str:
    """Conditional router: skips auditing if no valid files changed."""
    if not state.get("files_to_review"):
        logger.info("routing_to_end_no_files_found")
        return END
    return "audit_code"


# ─── Graph Construction ──────────────────────────────────────────

def create_review_graph():
    """Compile nodes and conditional paths into a stateful LangGraph workflow."""
    workflow = StateGraph(ReviewProcessingState)
    
    # Register agents as nodes
    workflow.add_node("fetch_diff", fetch_pr_diff_node)
    workflow.add_node("audit_code", audit_code_diff)
    workflow.add_node("write_tests", generate_pytest_files)
    
    # Establish entry sequence
    workflow.set_entry_point("fetch_diff")
    
    # Set up routing edges
    workflow.add_conditional_edges(
        "fetch_diff",
        route_review_decisions,
        {
            "audit_code": "audit_code",
            END: END
        }
    )
    
    workflow.add_edge("audit_code", "write_tests")
    workflow.add_edge("write_tests", END)
    
    return workflow.compile()


# ─── Public Entry Point ─────────────────────────────────────────

async def process_pull_request(payload: dict[str, Any]) -> dict[str, Any]:
    """Execute code review and test generation pipeline, saving results to database.

    Args:
        payload: Dictionary containing 'repo_name' and 'pr_number'.
    """
    repo_name = payload["repo_name"]
    pr_number = int(payload["pr_number"])
    
    logger.info("initiating_pr_process_pipeline", repo=repo_name, pr=pr_number)
    
    # Initialize state dictionary
    state: ReviewProcessingState = {
        "repo_name": repo_name,
        "pr_number": pr_number,
        "branch_name": "",
        "commit_sha": "",
        "author": "",
        "code_diff": "",
        "files_to_review": [],
        "suggestions": [],
        "test_files": [],
        "errors": [],
        "total_tokens_used": 0,
        "total_cost_usd": 0.0,
        "processing_start_time": time.time(),
        "duration_ms": 0.0
    }
    
    # Create and run compiled graph
    graph = create_review_graph()
    final_state = await graph.ainvoke(state)
    
    # Calculate execution duration
    duration = (time.time() - state["processing_start_time"]) * 1000.0
    
    # Save results to SQLite / PostgreSQL database
    pr_id = f"pr-{repo_name.replace('/', '-')}-{pr_number}"
    
    async with get_session() as session:
        # 1. Save PR log record
        pr_record = PullRequestRecord(
            id=pr_id,
            repo_name=repo_name,
            pr_number=pr_number,
            branch_name=final_state.get("branch_name", "main"),
            commit_sha=final_state.get("commit_sha", ""),
            title=f"Pull Request #{pr_number}",
            author=final_state.get("author", "unknown"),
            status="reviewed" if final_state.get("suggestions") else "pending"
        )
        await ReviewRepository.save_pr(session, pr_record)
        
        # 2. Save inline review suggestions
        for idx, sug in enumerate(final_state.get("suggestions", [])):
            suggestion_record = ReviewSuggestion(
                id=f"{pr_id}-sug-{idx}",
                pr_id=pr_id,
                file_path=sug.file_path,
                line_number=sug.line_number,
                severity=sug.severity,
                violation_rule=sug.violation_rule,
                description=sug.description,
                target_code=sug.target_code,
                suggested_code=sug.suggested_code,
                status="pending"
            )
            await ReviewRepository.save_suggestion(session, suggestion_record)
            
        # 3. Save auto-generated pytest suites
        for idx, test in enumerate(final_state.get("test_files", [])):
            test_record = GeneratedTest(
                id=f"{pr_id}-test-{idx}",
                pr_id=pr_id,
                file_path=test.file_path,
                test_code=test.test_code,
                status="pending"
            )
            await ReviewRepository.save_test(session, test_record)
            
    logger.info(
        "pr_process_pipeline_completed",
        pr_id=pr_id,
        suggestions=len(final_state.get("suggestions", [])),
        tests=len(final_state.get("test_files", [])),
        duration_ms=round(duration, 1)
    )
    
    return {
        "pr_id": pr_id,
        "status": "reviewed",
        "duration_ms": duration,
        "total_tokens": final_state.get("total_tokens_used", 0),
        "total_cost_usd": final_state.get("total_cost_usd", 0.0),
        "suggestions_count": len(final_state.get("suggestions", [])),
        "tests_count": len(final_state.get("test_files", [])),
        "errors": final_state.get("errors", [])
    }
