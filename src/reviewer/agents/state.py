"""LangGraph state schema definition for the review pipeline."""

from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from reviewer.models import GeneratedTestResult, ReviewComment


class ReviewProcessingState(TypedDict):
    """Accumulates state throughout the PR code audit and test generation graph."""

    # PR Metadata inputs
    repo_name: str
    pr_number: int
    branch_name: str
    commit_sha: str
    author: str
    
    # Processed inputs
    code_diff: str
    files_to_review: list[dict[str, str]]  # list of {"file_path": str, "diff_hunk": str}
    
    # Agent 1 (Auditor) output
    suggestions: list[ReviewComment]
    
    # Agent 2 (Generator) output
    test_files: list[GeneratedTestResult]
    
    # Telemetry and monitoring metadata
    errors: Annotated[list[str], operator.add]  # Accumulates string errors
    total_tokens_used: int
    total_cost_usd: float
    processing_start_time: float
    duration_ms: float
