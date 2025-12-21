import numpy as np
from typing import List, Dict
from anthropic import Anthropic
import voyageai
from app.agents.injection_agent import ContextInjectionAgent


class ContextRetrievalAgent:
    """Agent for semantic context retrieval using embeddings"""

    def __init__(self, anthropic_api_key: str, voyage_api_key: str):
        self.anthropic_client = Anthropic(api_key=anthropic_api_key)
        self.voyage_client = voyageai.Client(api_key=voyage_api_key)
        self.injection_agent = ContextInjectionAgent(anthropic_api_key=anthropic_api_key)
        self.facts_cache = []  # In-memory cache for MVP
        self.embeddings_cache = []  # Cached embeddings

    def add_facts(self, facts: List[Dict]) -> List[Dict]:
        """Add facts to the in-memory store with deduplication

        Returns:
            List of facts that were actually added (after deduplication)
        """
        added_facts = []

        for fact in facts:
            # Check for exact duplicates
            if fact in self.facts_cache:
                print(f"[Retrieval] Skipping exact duplicate: {fact.get('text')}")
                continue

            # Check for semantic duplicates
            if self._is_semantically_duplicate(fact):
                print(f"[Retrieval] Skipping semantically similar fact: {fact.get('text')}")
                continue

            # Add new unique fact
            self.facts_cache.append(fact)
            # Generate embedding for the fact
            embedding = self._get_embedding(fact['text'])
            self.embeddings_cache.append(embedding)
            added_facts.append(fact)
            print(f"[Retrieval] Added new fact: {fact.get('text')}")

        return added_facts

    def _is_semantically_duplicate(self, new_fact: Dict, threshold: float = 0.85) -> bool:
        """Check if a fact is semantically similar to any existing fact"""
        if not self.facts_cache:
            return False

        # Get embedding for new fact
        new_embedding = self._get_embedding(new_fact['text'])

        # Compare with all existing facts
        for i, existing_fact in enumerate(self.facts_cache):
            existing_embedding = self.embeddings_cache[i]
            similarity = self._cosine_similarity(new_embedding, existing_embedding)

            if similarity > threshold:
                print(f"[Retrieval] Found similar fact (similarity: {similarity:.4f}): '{existing_fact.get('text')}' vs '{new_fact.get('text')}'")
                return True

        return False

    def clear_cache(self):
        """Clear all cached facts and embeddings"""
        self.facts_cache.clear()
        self.embeddings_cache.clear()
        print("[Retrieval] Cache cleared")

    def _get_embedding(self, text: str) -> np.ndarray:
        """Get embedding for text using Voyage AI"""
        try:
            result = self.voyage_client.embed(
                texts=[text],
                model="voyage-3",
                input_type="document"
            )
            return np.array(result.embeddings[0])
        except Exception as e:
            print(f"Error getting embedding: {e}")
            # Return zero vector as fallback
            return np.zeros(1024)

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Calculate cosine similarity between two vectors"""
        dot_product = np.dot(vec1, vec2)
        norm_product = np.linalg.norm(vec1) * np.linalg.norm(vec2)

        if norm_product == 0:
            return 0.0

        return float(dot_product / norm_product)

    async def get_relevant_context(
        self,
        query: str,
        platform: str,
        limit: int = 5,
        use_agent: bool = True
    ) -> List[str]:
        """
        Retrieve relevant context using two-stage approach:
        1. Semantic search to get candidates
        2. Agent-based evaluation to select truly relevant facts

        Args:
            query: User's current query/message
            platform: Platform where query is from
            limit: Maximum number of facts to return
            use_agent: If True, use injection agent; if False, use similarity threshold only

        Returns:
            List of relevant fact texts to inject
        """

        if not self.facts_cache:
            print("[Retrieval] No facts in cache")
            return []

        print(f"[Retrieval] Query: '{query}' from platform: {platform}")
        print(f"[Retrieval] Total facts in cache: {len(self.facts_cache)}")
        print(f"[Retrieval] Agent-based injection: {use_agent}")

        # Get query embedding
        query_embedding = self._get_embedding(query)

        # Stage 1: Calculate semantic similarities
        similarities = []
        for i, fact in enumerate(self.facts_cache):
            # Skip facts from the same platform
            if fact.get('platform') == platform:
                print(f"[Retrieval] Skipping fact from same platform: {fact.get('text')}")
                continue

            fact_embedding = self.embeddings_cache[i]
            similarity = self._cosine_similarity(query_embedding, fact_embedding)

            print(f"[Retrieval] Fact: '{fact.get('text')}' | Similarity: {similarity:.4f}")

            similarities.append({
                'fact': fact,
                'similarity': similarity
            })

        # Sort by similarity
        similarities.sort(key=lambda x: x['similarity'], reverse=True)

        if use_agent:
            # Stage 2: Use injection agent to intelligently select relevant facts
            # Get more candidates for the agent to evaluate (top 10-15)
            candidate_count = min(15, len(similarities))
            # Lower threshold for candidates - let the agent decide what's relevant
            candidates = [s for s in similarities[:candidate_count] if s['similarity'] > 0.3]

            if not candidates:
                print("[Retrieval] No candidates above minimum threshold (0.3)")
                return []

            print(f"[Retrieval] Passing {len(candidates)} candidates to injection agent")

            # Use injection agent to select relevant facts
            context = await self.injection_agent.select_relevant_context(
                query=query,
                candidates=candidates,
                platform=platform
            )

            print(f"[Retrieval] Agent selected {len(context)} facts to inject")
            return context[:limit]  # Respect the limit

        else:
            # Fallback: Traditional similarity threshold approach
            top_results = similarities[:limit]
            context = []
            for result in top_results:
                if result['similarity'] > 0.51:  # Threshold for relevance
                    print(f"[Retrieval] Including: '{result['fact']['text']}' (similarity: {result['similarity']:.4f})")
                    context.append(result['fact']['text'])

            print(f"[Retrieval] Returning {len(context)} context items (threshold-based)")
            return context

    async def understand_query(self, query: str) -> Dict:
        """Use Claude to extract intent and entities from query"""
        try:
            response = self.anthropic_client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=512,
                messages=[{
                    "role": "user",
                    "content": f"""Analyze this query and extract:
1. The main topic/intent
2. Key entities mentioned
3. What kind of context would be relevant

Query: "{query}"

Return JSON only:
{{
  "intent": "brief description",
  "entities": ["entity1", "entity2"],
  "context_needs": "what context would help"
}}"""
                }]
            )

            content = response.content[0].text.strip()

            # Parse JSON from response
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()

            import json
            return json.loads(content)

        except Exception as e:
            print(f"Error understanding query: {e}")
            return {
                "intent": "unknown",
                "entities": [],
                "context_needs": "any relevant context"
            }
