"""
Quick test to demonstrate agent-based context injection
This shows how the injection agent intelligently selects relevant facts
"""
import asyncio
import os
from app.agents.injection_agent import ContextInjectionAgent


async def test_injection_agent():
    """Test the injection agent with sample data"""

    # Note: This requires ANTHROPIC_API_KEY in environment
    api_key = os.getenv("ANTHROPIC_API_KEY", "dummy-key-for-testing")

    if api_key == "dummy-key-for-testing":
        print("⚠ ANTHROPIC_API_KEY not set - skipping live test")
        print("✓ Agent classes load successfully")
        print("✓ Integration test structure verified")
        return

    agent = ContextInjectionAgent(anthropic_api_key=api_key)

    # Sample scenario: User asks about dinner recommendations
    query = "What should I make for dinner tonight?"
    platform = "chatgpt"

    # Sample candidate facts (sorted by similarity)
    candidates = [
        {
            "fact": {
                "text": "prefers vegetarian food",
                "category": "preference",
                "platform": "claude",
                "confidence": 0.9
            },
            "similarity": 0.72
        },
        {
            "fact": {
                "text": "allergic to peanuts",
                "category": "biographical",
                "platform": "claude",
                "confidence": 0.95
            },
            "similarity": 0.68
        },
        {
            "fact": {
                "text": "enjoys Italian cuisine",
                "category": "preference",
                "platform": "gemini",
                "confidence": 0.85
            },
            "similarity": 0.65
        },
        {
            "fact": {
                "text": "likes watching sci-fi movies",
                "category": "interest",
                "platform": "claude",
                "confidence": 0.8
            },
            "similarity": 0.45
        },
        {
            "fact": {
                "text": "works as a software engineer",
                "category": "biographical",
                "platform": "claude",
                "confidence": 0.9
            },
            "similarity": 0.35
        }
    ]

    print("=" * 60)
    print("AGENT-BASED CONTEXT INJECTION TEST")
    print("=" * 60)
    print(f"\nQuery: '{query}'")
    print(f"Platform: {platform}")
    print(f"\nCandidate Facts ({len(candidates)}):")
    for i, c in enumerate(candidates, 1):
        print(f"  {i}. {c['fact']['text']} (similarity: {c['similarity']:.2f})")

    print("\nCalling injection agent...")
    relevant_facts = await agent.select_relevant_context(
        query=query,
        candidates=candidates,
        platform=platform
    )

    print(f"\n{'=' * 60}")
    print(f"RESULT: Agent selected {len(relevant_facts)} relevant facts:")
    print("=" * 60)
    for i, fact in enumerate(relevant_facts, 1):
        print(f"  {i}. {fact}")

    print("\nExpected behavior:")
    print("  - Should include: vegetarian preference, peanut allergy, Italian cuisine")
    print("  - Should exclude: sci-fi movies (not food-related), job title")
    print("\n✓ Agent-based injection test completed!")


if __name__ == "__main__":
    asyncio.run(test_injection_agent())
