"""Pydantic data models for the review application."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class TokenUsage(BaseModel):
    """Data transfer object mapping LLM usage and API costs."""
    
    model: str
    provider: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    cost_usd: float = 0.0
    agent_name: str = ""
    operation: str = ""


class ReviewComment(BaseModel):
    """Represents a single rule violation or improvement recommendation."""
    
    file_path: str = Field(description="Target file relative path")
    line_number: int | None = Field(default=None, description="Starting line of code block being flagged")
    severity: str = Field(description="Issue severity: 'style', 'security', or 'error'")
    violation_rule: str | None = Field(default=None, description="Rule code or category matched in vector db")
    description: str = Field(description="Clear explanation of violation and fix recommendation")
    target_code: str | None = Field(default=None, description="The original problematic code segment")
    suggested_code: str | None = Field(default=None, description="Optional drop-in code fix patch")


class ReviewResult(BaseModel):
    """Aggregate result from PR diff auditing agent."""
    
    suggestions: list[ReviewComment] = Field(default_factory=list)


class GeneratedTestResult(BaseModel):
    """Pytest file code block returned by code generation agent."""
    
    file_path: str = Field(description="Target test file path (e.g. tests/test_math.py)")
    test_code: str = Field(description="Full python pytest code block")
