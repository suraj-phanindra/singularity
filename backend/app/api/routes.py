import time
import os
from fastapi import APIRouter, HTTPException, Depends
from app.models.schemas import (
    ExtractionRequest,
    ExtractionResponse,
    RetrievalRequest,
    RetrievalResponse,
    HealthResponse
)
from app.agents.extraction_agent import extract_context
from app.agents.retrieval_agent import ContextRetrievalAgent
from app.auth.middleware import get_current_user, get_optional_user, AuthenticatedUser


router = APIRouter()

# Per-user retrieval agents (in-memory for MVP)
# Format: {user_id: ContextRetrievalAgent}
user_agents = {}

# Global keys (loaded on startup)
_anthropic_key = None
_voyage_key = None


def init_retrieval_agent(anthropic_key: str, voyage_key: str):
    """Store API keys for creating per-user agents."""
    global _anthropic_key, _voyage_key
    _anthropic_key = anthropic_key
    _voyage_key = voyage_key


def get_user_agent(user_id: str) -> ContextRetrievalAgent:
    """Get or create a retrieval agent for a specific user."""
    global user_agents, _anthropic_key, _voyage_key

    if user_id not in user_agents:
        if not _anthropic_key or not _voyage_key:
            raise HTTPException(status_code=500, detail="API keys not configured")

        user_agents[user_id] = ContextRetrievalAgent(
            anthropic_api_key=_anthropic_key,
            voyage_api_key=_voyage_key
        )

    return user_agents[user_id]


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint (public)."""
    return HealthResponse(
        status="healthy",
        version="0.2.0",
        backends={
            "anthropic": "connected" if _anthropic_key else "not configured",
            "voyage": "connected" if _voyage_key else "not configured",
            "supabase": "connected" if os.getenv("SUPABASE_URL") else "not configured"
        }
    )


@router.post("/api/extract", response_model=ExtractionResponse)
async def extract_endpoint(
    request: ExtractionRequest,
    user: AuthenticatedUser = Depends(get_current_user)
):
    """Extract context from a conversation message (authenticated)."""
    start_time = time.time()

    try:
        anthropic_key = os.getenv("ANTHROPIC_API_KEY")

        if not anthropic_key:
            raise HTTPException(status_code=500, detail="ANTHROPIC_API_KEY not configured")

        # Extract facts
        facts = await extract_context(request.message, anthropic_key)

        # Get user-specific retrieval agent
        retrieval_agent = get_user_agent(user.user_id)

        # Add facts to user's cache (with deduplication)
        added_facts = []
        facts_dict = [fact.dict() for fact in facts]
        added_facts_dict = retrieval_agent.add_facts(facts_dict)

        # Convert back to Fact objects
        from app.models.schemas import Fact
        added_facts = [Fact(**fact_dict) for fact_dict in added_facts_dict]

        processing_time = time.time() - start_time

        return ExtractionResponse(
            success=True,
            facts=added_facts,
            processingTime=processing_time
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"Extraction error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/retrieve", response_model=RetrievalResponse)
async def retrieve_endpoint(
    request: RetrievalRequest,
    user: AuthenticatedUser = Depends(get_current_user)
):
    """Retrieve relevant context for a query (authenticated)."""

    try:
        # Get user-specific retrieval agent
        retrieval_agent = get_user_agent(user.user_id)

        # Get relevant context
        context = await retrieval_agent.get_relevant_context(
            query=request.query,
            platform=request.platform,
            limit=request.limit
        )

        return RetrievalResponse(
            context=context,
            sources=[]
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"Retrieval error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/clear")
async def clear_cache_endpoint(
    user: AuthenticatedUser = Depends(get_current_user)
):
    """Clear user's backend cache (facts and embeddings)."""
    try:
        if user.user_id in user_agents:
            user_agents[user.user_id].clear_cache()
            return {"success": True, "message": "Your context cache cleared"}
        else:
            return {"success": True, "message": "No cache to clear"}
    except Exception as e:
        print(f"Clear cache error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/api/me")
async def get_current_user_info(
    user: AuthenticatedUser = Depends(get_current_user)
):
    """Get current user info (for debugging/display)."""
    return {
        "user_id": user.user_id,
        "email": user.email
    }
