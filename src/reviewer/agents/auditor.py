"""Style Guide Auditor Agent node for LangGraph."""

from __future__ import annotations

import json
from typing import Any

from reviewer.agents.state import ReviewProcessingState
from reviewer.config import get_settings
from reviewer.integrations.llm_client import LLMClient
from reviewer.logging import get_logger
from reviewer.models import ReviewComment
from reviewer.vectorstore import StyleGuideStore

logger = get_logger(__name__)


async def audit_code_diff(state: ReviewProcessingState) -> dict[str, Any]:
    """Agent node that compares git diff hunks against Chroma DB style rules.

    KEY LESSON: Retrieval-Augmented Review (RAG)
    ────────────────────────────────────────────
    Rather than dumping thousands of lines of style guidelines into the LLM context
    window (which increases latency and costs, and confuses the model), we run a
    semantic vector query. We query Chroma for rules relevant to the specific file
    diff. E.g., if a SQL query is modified, we retrieve the SQL injection prevention
    guidelines. This keeps prompts highly focused and token cost minimal.
    """
    logger.info("auditor_node_started", repo=state["repo_name"], pr=state["pr_number"])
    
    settings = get_settings()
    llm = LLMClient(settings)
    store = StyleGuideStore()
    
    suggestions: list[ReviewComment] = []
    tokens = 0
    cost = 0.0
    errors: list[str] = []
    
    # Audit each changed file diff hunk in parallel or sequence
    for file_info in state.get("files_to_review", []):
        file_path = file_info["file_path"]
        diff_hunk = file_info["diff_hunk"]
        
        if not diff_hunk.strip():
            continue
            
        # 1. Semantic query from Vector Store
        try:
            # Query Chroma for 3 rules closest to this file content or diff
            matched_rules = store.query_similar_rules(diff_hunk, limit=2)
            rules_context = ""
            for rule in matched_rules:
                rules_context += f"Rule ID: {rule['rule_id']}\nTitle: {rule['title']}\nCategory: {rule['category']}\nDescription: {rule['description']}\nExample:\n{rule['example_code']}\n\n"
        except Exception as e:
            logger.warning("vector_query_failed_falling_back_to_defaults", error=str(e))
            rules_context = "Apply general PEP8 naming, async non-blocking execution, and SQL injection security standards."
            errors.append(f"Chroma DB query failed for {file_path}: {e}")

        # 2. Invoke LLM for Audit
        system_prompt = (
            "You are an expert Senior Python Code Reviewer. Your task is to analyze code changes (git diffs) "
            "against specified Coding Guidelines and flag style, security, or syntax errors.\n\n"
            "CODELINE GUIDELINES TO CHECK AGAINST:\n"
            f"{rules_context}\n"
            "INSTRUCTIONS:\n"
            "- Only report actual violations of the guidelines or critical syntax/security bugs.\n"
            "- If the code does not violate any rule, return an empty suggestions list.\n"
            "- The line numbers provided must correspond directly to the added lines (starting with '+') in the diff.\n"
            "- Provide a clear description and a drops-in 'suggested_code' patch replacement where possible."
        )
        
        prompt = (
            f"Review this diff for the file '{file_path}':\n\n"
            "```diff\n"
            f"{diff_hunk}\n"
            "```\n\n"
            "Provide your findings in this JSON schema:\n"
            "{\n"
            "  \"suggestions\": [\n"
            "    {\n"
            "      \"file_path\": \"relative file path string\",\n"
            "      \"line_number\": 15,\n"
            "      \"severity\": \"style\" or \"security\" or \"error\",\n"
            "      \"violation_rule\": \"id of the guideline matched (e.g. pep8_naming)\",\n"
            "      \"description\": \"markdown explanation and recommendation\",\n"
            "      \"target_code\": \"the specific bad lines of code from the diff\",\n"
            "      \"suggested_code\": \"the complete replacement lines of code\"\n"
            "    }\n"
            "  ]\n"
            "}"
        )
        
        try:
            # We call the fast tier model to do quick style checks
            result_json, usage = await llm.call_structured(
                prompt=prompt,
                system=system_prompt,
                tier="fast",
                agent_name="auditor",
                operation=f"review_{file_path}"
            )
            
            # Accumulate token metrics
            tokens += usage.total_tokens
            cost += usage.cost_usd
            
            # Map JSON to ReviewComment models
            raw_comments = result_json.get("suggestions", [])
            for c in raw_comments:
                suggestions.append(
                    ReviewComment(
                        file_path=file_path,  # Force match correct file
                        line_number=c.get("line_number"),
                        severity=c.get("severity", "style"),
                        violation_rule=c.get("violation_rule"),
                        description=c.get("description", "Code violation found."),
                        target_code=c.get("target_code"),
                        suggested_code=c.get("suggested_code"),
                    )
                )
                
        except Exception as e:
            logger.error("auditor_agent_call_failed", file_path=file_path, error=str(e))
            errors.append(f"Auditor failed for {file_path}: {e}")

    logger.info("auditor_node_completed", suggestions_found=len(suggestions), total_cost=cost)
    
    return {
        "suggestions": suggestions,
        "total_tokens_used": state.get("total_tokens_used", 0) + tokens,
        "total_cost_usd": state.get("total_cost_usd", 0.0) + cost,
        "errors": errors
    }
