"""
Local JSON Knowledge Base search service.

Provides keyword and token-overlap search over company info, policies,
FAQs, and response templates without requiring a vector database.
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.core.config import get_settings


def _tokenize(text: str) -> set[str]:
    """Extract lowercase alphanumeric tokens for simple relevance scoring."""
    return set(re.findall(r"[a-z0-9]+", text.lower()))


class KnowledgeBaseService:
    """Loads and searches the local JSON knowledge base."""

    def __init__(self, kb_path: Optional[str] = None):
        settings = get_settings()
        self.kb_path = Path(kb_path or settings.KNOWLEDGE_BASE_PATH)

    def load(self) -> Dict[str, Any]:
        """Load the knowledge base JSON file from disk."""
        if not self.kb_path.exists():
            return {"company": {}, "policies": [], "faqs": [], "templates": []}
        with open(self.kb_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def search(
        self,
        query: str,
        category: Optional[str] = None,
        limit: int = 5,
    ) -> Dict[str, Any]:
        """
        Search policies, FAQs, and templates matching `query` and optional `category`.
        Returns company metadata plus top-ranked relevant entries.
        """
        kb = self.load()
        query_tokens = _tokenize(query)
        scored_items: List[tuple[float, Dict[str, Any]]] = []

        def score_entry(entry_type: str, item: Dict[str, Any], text_fields: List[str]):
            score = 0.0
            item_category = item.get("category", "")
            if category and item_category.lower() == category.lower():
                score += 2.0

            keywords = [kw.lower() for kw in item.get("keywords", [])]
            query_lower = query.lower()
            for kw in keywords:
                if kw in query_lower:
                    score += 3.0

            combined_text = " ".join(str(item.get(f, "")) for f in text_fields)
            item_tokens = _tokenize(combined_text)
            overlap = query_tokens.intersection(item_tokens)
            score += len(overlap) * 0.6

            if score > 0:
                scored_items.append(
                    (
                        score,
                        {
                            "type": entry_type,
                            "id": item.get("id"),
                            "title": item.get("title") or item.get("question"),
                            "category": item_category,
                            "content": (
                                item.get("content")
                                or item.get("answer")
                                or item.get("template")
                            ),
                            "relevance_score": round(score, 2),
                        },
                    )
                )

        for p in kb.get("policies", []):
            score_entry("policy", p, ["title", "content"])
        for faq in kb.get("faqs", []):
            score_entry("faq", faq, ["question", "answer"])
        for tpl in kb.get("templates", []):
            score_entry("template", tpl, ["title", "template"])

        scored_items.sort(key=lambda x: x[0], reverse=True)
        matches = [item for _, item in scored_items[:limit]]

        return {
            "company": kb.get("company", {}),
            "query": query,
            "category_filter": category,
            "matches": matches,
            "total_matches": len(matches),
        }
