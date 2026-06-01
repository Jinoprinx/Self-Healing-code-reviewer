"""API routes for managing vector style guidelines."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from reviewer.api.schemas import RuleCreateRequest, RuleResponse
from reviewer.vectorstore import StyleGuideStore

router = APIRouter()


@router.get("/rules", response_model=list[RuleResponse], tags=["Style Guidelines"])
async def list_rules():
    """Retrieve all coding guidelines indexed in the Chroma Vector DB."""
    store = StyleGuideStore()
    rules = store.get_all_rules()
    return [
        RuleResponse(
            rule_id=r["rule_id"],
            title=r["title"],
            category=r["category"],
            description=r["description"],
            example_code=r["example_code"],
        )
        for r in rules
    ]


@router.post("/rules", response_model=dict[str, str], tags=["Style Guidelines"])
async def create_rule(body: RuleCreateRequest):
    """Add a new coding guideline to the Vector DB for semantic review searches."""
    store = StyleGuideStore()
    try:
        store.add_rule(
            rule_id=body.rule_id,
            title=body.title,
            category=body.category,
            description=body.description,
            example_code=body.example_code,
        )
        return {"status": "success", "message": f"Rule '{body.title}' successfully indexed"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to add rule to vector store: {e}")
