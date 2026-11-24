"""Retrieval coordinator combining BM25 search with query expansion and polarity tracking."""

from typing import Any, Dict, List, Optional, Tuple

from forge.ingestion.indexer import BM25Index
from forge.ingestion.models import Chunk
from forge.retrieval.expansion import QueryExpander


class HybridRetriever:
    """Wraps BM25Index with dynamic vocabulary query expansion and polarity detection."""

    STOPWORDS = {
        "a", "an", "the", "and", "or", "in", "on", "at", "to", "for", "of", "with",
        "by", "from", "as", "is", "are", "was", "were", "be", "been", "being",
    }

    def __init__(self, index: BM25Index):
        self.index = index
        # Initialize QueryExpander with the actual indexed vocabulary from the corpus
        corpus_vocab = set(index.inverted_index.keys())
        self.expander = QueryExpander(index_vocabulary=corpus_vocab)

    def retrieve(self, query: str, top_k: int = 5) -> List[Tuple[Chunk, float, Dict[str, Any]]]:
        """
        Execute multi-stage retrieval:
        1. Checks query negation polarity.
        2. Queries with both raw and expanded queries (filtering stopwords).
        3. Fuses and re-ranks scores.
        4. Annotates chunks with prohibition/permission polarity.
        """
        has_negation = self.expander.detect_negation(query)

        # Remove stopwords from raw query to prevent common words like 'for' dominating scores
        clean_query_tokens = [w for w in query.split() if w.lower() not in self.STOPWORDS]
        effective_query = " ".join(clean_query_tokens) if clean_query_tokens else query

        expanded_query = self.expander.expand_query(effective_query)

        # 1. Score with raw query (60% weight)
        raw_results = self.index.query(effective_query, top_k=top_k * 2)

        # 2. Score with expanded query (40% weight)
        expanded_results = self.index.query(expanded_query, top_k=top_k * 2)

        # 3. Fuse scores (weighted: 60% raw, 40% expanded)
        combined_scores: Dict[str, float] = {}
        chunks_map: Dict[str, Chunk] = {}

        for chunk, score in raw_results:
            combined_scores[chunk.chunk_id] = score * 0.60
            chunks_map[chunk.chunk_id] = chunk

        for chunk, score in expanded_results:
            combined_scores[chunk.chunk_id] = combined_scores.get(chunk.chunk_id, 0.0) + score * 0.40
            chunks_map[chunk.chunk_id] = chunk

        # 4. Sort descending and take top_k
        ranked = sorted(combined_scores.items(), key=lambda item: item[1], reverse=True)[:top_k]

        annotated_results: List[Tuple[Chunk, float, Dict[str, Any]]] = []
        for cid, score in ranked:
            c = chunks_map[cid]
            polarity = self.expander.classify_statement_polarity(c.content)
            metadata = {
                "has_query_negation": has_negation,
                "chunk_polarity": polarity,
                "is_prohibition": (polarity == "PROHIBITION"),
            }
            annotated_results.append((c, score, metadata))

        return annotated_results
