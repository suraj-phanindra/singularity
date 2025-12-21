import json
from typing import List, Dict
from anthropic import Anthropic
from llama_index.core.workflow import Workflow, step, StartEvent, StopEvent


class ContextInjectionWorkflow(Workflow):
    """LlamaIndex workflow for intelligently deciding which context to inject"""

    def __init__(self, anthropic_api_key: str):
        super().__init__()
        self.client = Anthropic(api_key=anthropic_api_key)

    @step
    async def evaluate_relevance(self, ev: StartEvent) -> StopEvent:
        """Use Claude to evaluate which candidate facts are relevant to inject"""
        query: str = ev.get("query")
        candidates: List[Dict] = ev.get("candidates")
        platform: str = ev.get("platform")

        # If no candidates, return empty
        if not candidates:
            return StopEvent(result=[])

        # Build the prompt for Claude to evaluate relevance
        candidates_text = "\n".join([
            f"{i+1}. {candidate['fact']['text']} "
            f"(from {candidate['fact'].get('platform', 'unknown')}, "
            f"category: {candidate['fact'].get('category', 'unknown')}, "
            f"similarity: {candidate['similarity']:.3f})"
            for i, candidate in enumerate(candidates)
        ])

        prompt = f"""You are a context injection agent. Your job is to decide which facts from the user's history are TRULY relevant to inject into their current conversation.

Current Platform: {platform}
User's Query/Message: "{query}"

Available Facts (ordered by semantic similarity):
{candidates_text}

For each fact, decide if it should be injected into the conversation. A fact should be injected if:
✓ It provides valuable context that helps answer the query
✓ It reveals a preference/constraint that would improve the AI's response
✓ It contains information the user might have forgotten to mention
✓ It would prevent the AI from making wrong assumptions

A fact should NOT be injected if:
✗ It's only tangentially related
✗ It's too general or vague to be useful
✗ The user's query already implies this information
✗ It would be noise rather than signal

IMPORTANT: Be selective! Only inject facts that genuinely improve the conversation. It's better to inject 1-2 highly relevant facts than 5 marginally related ones.

Return ONLY a JSON array of fact indices (1-based) that should be injected, ordered by importance:
[1, 3, 5]

If no facts are relevant, return an empty array:
[]

Return JSON array only, no other text:"""

        try:
            response = self.client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=512,
                messages=[{
                    "role": "user",
                    "content": prompt
                }]
            )

            # Parse response
            content = response.content[0].text.strip()

            # Extract JSON from potential markdown code blocks
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()

            selected_indices = json.loads(content)

            # Convert 1-based indices to actual facts
            relevant_facts = []
            for idx in selected_indices:
                if 1 <= idx <= len(candidates):
                    fact_text = candidates[idx - 1]['fact']['text']
                    similarity = candidates[idx - 1]['similarity']
                    relevant_facts.append(fact_text)
                    print(f"[Injection Agent] ✓ Injecting fact #{idx}: '{fact_text}' (similarity: {similarity:.3f})")

            if not relevant_facts:
                print(f"[Injection Agent] No facts deemed relevant for query: '{query}'")
            else:
                print(f"[Injection Agent] Injecting {len(relevant_facts)}/{len(candidates)} candidate facts")

            return StopEvent(result=relevant_facts)

        except Exception as e:
            print(f"[Injection Agent] Error evaluating relevance: {e}")
            # Fallback: use similarity threshold
            fallback_facts = []
            for candidate in candidates[:3]:  # Top 3 by similarity
                if candidate['similarity'] > 0.6:
                    fallback_facts.append(candidate['fact']['text'])
            print(f"[Injection Agent] Fallback: returning {len(fallback_facts)} facts by similarity")
            return StopEvent(result=fallback_facts)


class ContextInjectionAgent:
    """Agent for intelligently deciding which context to inject into conversations"""

    def __init__(self, anthropic_api_key: str):
        self.anthropic_api_key = anthropic_api_key

    async def select_relevant_context(
        self,
        query: str,
        candidates: List[Dict],
        platform: str
    ) -> List[str]:
        """
        Use AI agent to select which candidate facts are truly relevant

        Args:
            query: The user's current query/message
            candidates: List of candidate facts with similarity scores
                       Format: [{'fact': {...}, 'similarity': float}, ...]
            platform: The platform where the query is from

        Returns:
            List of fact texts that should be injected
        """
        workflow = ContextInjectionWorkflow(anthropic_api_key=self.anthropic_api_key)

        result = await workflow.run(
            query=query,
            candidates=candidates,
            platform=platform
        )

        return result if isinstance(result, list) else []
