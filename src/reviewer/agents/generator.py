"""Self-Healing Code and Test Generator Agent node for LangGraph."""

from __future__ import annotations

import os
import re
from typing import Any

from reviewer.agents.state import ReviewProcessingState
from reviewer.config import get_settings
from reviewer.integrations.github_client import GitHubClient
from reviewer.integrations.llm_client import LLMClient
from reviewer.logging import get_logger
from reviewer.models import GeneratedTestResult

logger = get_logger(__name__)


async def generate_pytest_files(state: ReviewProcessingState) -> dict[str, Any]:
    """Agent node that automatically writes pytest suites for all updated modules.

    KEY LESSON: Auto-Testing as a Quality Multiplier
    ────────────────────────────────────────────────
    Writing unit tests is one of the most tedious tasks for developers, but is
    essential for production stability. By isolating modified files in the diff,
    we can invoke the primary LLM (Claude 3.5 Sonnet) to write robust, edge-case
    covering pytest suites. This proves to recruiters you understand the SDLC
    and MLOps requirements of production platforms.
    """
    logger.info("generator_node_started", repo=state["repo_name"], pr=state["pr_number"])
    
    settings = get_settings()
    llm = LLMClient(settings)
    github = GitHubClient(settings)
    
    test_files: list[GeneratedTestResult] = []
    tokens = 0
    cost = 0.0
    errors: list[str] = []
    
    # 1. Identify python files that were added or modified
    files_to_test = []
    for file_info in state.get("files_to_review", []):
        file_path = file_info["file_path"]
        if file_path.endswith(".py") and not file_path.startswith("tests/"):
            files_to_test.append(file_path)
            
    if not files_to_test:
        logger.info("no_python_files_found_for_test_generation")
        return {"test_files": []}

    # 2. Fetch full file contents and write test files
    for file_path in files_to_test:
        try:
            # Fetch original full code for context (needed to generate accurate tests)
            file_code = await github.get_file_content(
                repo_name=state["repo_name"],
                commit_sha=state["commit_sha"],
                file_path=file_path
            )
        except Exception as e:
            logger.warning("could_not_fetch_file_content_falling_back_to_diff", path=file_path, error=str(e))
            file_code = f"# Diff hunk context:\n{file_info['diff_hunk']}"
            
        system_prompt = (
            "You are an expert Python QA and Test Automation Engineer. Your task is to write a comprehensive "
            "unit test suite using the `pytest` library for the provided Python module.\n\n"
            "INSTRUCTIONS:\n"
            "- Write clean, idiomatic, executable test code.\n"
            "- Test happy paths, boundary edge cases (empty strings, None, division by zero), and raise expected exceptions.\n"
            "- Mock databases, remote network APIs, or filesystem writes using `pytest-mock` or `unittest.mock`.\n"
            "- Return ONLY the clean python code block. Do not include markdown headers, prose explanations, or trailing commentary."
        )
        
        prompt = (
            f"Write a pytest suite for the following module '{file_path}':\n\n"
            "```python\n"
            f"{file_code}\n"
            "```\n\n"
            "Ensure the test suite imports code from this module correctly. Return the full test code block."
        )
        
        try:
            # Call primary tier model for test generation reasoning
            raw_response, usage = await llm.call_primary(
                prompt=prompt,
                system=system_prompt,
                agent_name="generator",
                operation=f"test_generation_{file_path}"
            )
            
            tokens += usage.total_tokens
            cost += usage.cost_usd
            
            # Clean markdown formatting blocks
            test_code = raw_response.strip()
            if "```python" in test_code:
                # Extract text between code fences
                match = re.search(r"```python(.*?)```", test_code, re.DOTALL)
                if match:
                    test_code = match.group(1).strip()
            elif "```" in test_code:
                match = re.search(r"```(.*?)```", test_code, re.DOTALL)
                if match:
                    test_code = match.group(1).strip()

            # Determine output test path (e.g. tests/test_utils.py)
            filename = os.path.basename(file_path)
            test_filename = f"test_{filename}"
            
            # Reconstruct test path under tests/ folder structure
            test_path = f"tests/{test_filename}"
            
            test_files.append(
                GeneratedTestResult(
                    file_path=test_path,
                    test_code=test_code
                )
            )
            
        except Exception as e:
            logger.error("test_generation_failed", file=file_path, error=str(e))
            errors.append(f"Test generator failed for {file_path}: {e}")

    logger.info("generator_node_completed", tests_generated=len(test_files), total_cost=cost)
    
    return {
        "test_files": test_files,
        "total_tokens_used": state.get("total_tokens_used", 0) + tokens,
        "total_cost_usd": state.get("total_cost_usd", 0.0) + cost,
        "errors": errors
    }
