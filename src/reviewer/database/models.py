"""SQLAlchemy ORM models for pull request reviews."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    """Declarative Base class for all review schemas."""
    pass


class PullRequestRecord(Base):
    """Stores logs and metadata of pull requests processed by the agent."""
    __tablename__ = "pull_requests"

    id = Column(String(36), primary_key=True)  # UUID or GitHub PR Node ID
    repo_name = Column(String(255), nullable=False)
    pr_number = Column(Integer, nullable=False)
    branch_name = Column(String(255), nullable=False)
    commit_sha = Column(String(40), nullable=False)
    title = Column(String(255), nullable=True)
    author = Column(String(100), nullable=True)
    status = Column(String(50), default="pending", nullable=False)  # pending, reviewed, accepted, rejected
    
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    suggestions = relationship(
        "ReviewSuggestion",
        back_populates="pull_request",
        cascade="all, delete-orphan",
    )
    generated_tests = relationship(
        "GeneratedTest",
        back_populates="pull_request",
        cascade="all, delete-orphan",
    )


class ReviewSuggestion(Base):
    """Stores individual coding violations and code recommendations."""
    __tablename__ = "review_suggestions"

    id = Column(String(36), primary_key=True)  # UUID
    pr_id = Column(String(36), ForeignKey("pull_requests.id", ondelete="CASCADE"), nullable=False)
    file_path = Column(String(512), nullable=False)
    line_number = Column(Integer, nullable=True)
    severity = Column(String(50), nullable=False)  # style, security, error
    violation_rule = Column(String(255), nullable=True)  # Matched rule name in Chroma
    description = Column(Text, nullable=False)  # Markdown text review explanation
    
    target_code = Column(Text, nullable=True)  # The buggy lines
    suggested_code = Column(Text, nullable=True)  # Suggested replacement code patch
    
    status = Column(String(50), default="pending", nullable=False)  # pending, approved, rejected, modified
    feedback = Column(Text, nullable=True)  # Developer feedback if rejected
    
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    pull_request = relationship("PullRequestRecord", back_populates="suggestions")


class GeneratedTest(Base):
    """Stores pytest unit test files automatically written by the agent."""
    __tablename__ = "generated_tests"

    id = Column(String(36), primary_key=True)  # UUID
    pr_id = Column(String(36), ForeignKey("pull_requests.id", ondelete="CASCADE"), nullable=False)
    file_path = Column(String(512), nullable=False)  # target test file path (e.g. tests/test_math.py)
    test_code = Column(Text, nullable=False)  # python pytest code
    
    status = Column(String(50), default="pending", nullable=False)  # pending, approved, pushed
    
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    pull_request = relationship("PullRequestRecord", back_populates="generated_tests")
