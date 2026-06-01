"""Pydantic API request and response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class PRTriggerRequest(BaseModel):
    """Payload to manually trigger a pull request audit (sandbox demo)."""
    repo_name: str = Field(default="JinoPrinx/self-healing-code-reviewer")
    pr_number: int = Field(default=12)


class ReviewCommentResponse(BaseModel):
    """API response model mapping details of a code audit suggestion."""
    id: str
    file_path: str
    line_number: int | None
    severity: str
    violation_rule: str | None
    description: str
    target_code: str | None
    suggested_code: str | None
    status: str
    feedback: str | None
    created_at: datetime


class GeneratedTestResponse(BaseModel):
    """API response model for an auto-generated pytest file."""
    id: str
    file_path: str
    test_code: str
    status: str
    created_at: datetime


class PRDetailResponse(BaseModel):
    """PR detail response containing suggestions and test suites."""
    id: str
    repo_name: str
    pr_number: int
    branch_name: str
    commit_sha: str
    title: str | None
    author: str | None
    status: str
    created_at: datetime
    updated_at: datetime
    suggestions: list[ReviewCommentResponse]
    generated_tests: list[GeneratedTestResponse]


class PRListResponse(BaseModel):
    """PR index list response with pagination metrics."""
    pull_requests: list[PRDetailResponse]
    total: int
    limit: int
    offset: int


class ActionSuggestionRequest(BaseModel):
    """Payload to approve/reject a review suggestion."""
    status: str = Field(description="approved or rejected")
    feedback: str | None = Field(default=None, description="Optional text describing rejection reasoning")


class RuleCreateRequest(BaseModel):
    """Payload to insert a new coding style rule into the Chroma vector DB."""
    rule_id: str
    title: str
    category: str
    description: str
    example_code: str


class RuleResponse(BaseModel):
    """Vector database rule details response."""
    rule_id: str
    title: str
    category: str
    description: str
    example_code: str
