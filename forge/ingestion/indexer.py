"""Zero-dependency pure-Python & NumPy Okapi BM25 retrieval index."""

import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from forge.ingestion.models import Chunk, ChunkMetadata


class BM25Index:
    """Okapi BM25 lexical retrieval engine with JSON persistence."""

    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.chunks: Dict[str, Chunk] = {}
        self.doc_lengths: Dict[str, int] = {}
        self.avg_doc_len: float = 0.0
        self.doc_count: int = 0
        self.inverted_index: Dict[str, Dict[str, int]] = {}  # term -> {chunk_id: tf}
        self.idf: Dict[str, float] = {}  # term -> idf

    @staticmethod
    def tokenize(text: str) -> List[str]:
        """Extract alphanumeric tokens while preserving hyphens and dots in part numbers/codes."""
        return re.findall(r"\b[a-zA-Z0-9_\-\.]+\b", text.lower())

    def add_chunks(self, chunks: List[Chunk]) -> None:
        """Index a batch of chunks and recalculate corpus statistics."""
        for chunk in chunks:
            self.chunks[chunk.chunk_id] = chunk
            tokens = self.tokenize(chunk.content)
            doc_len = len(tokens)
            self.doc_lengths[chunk.chunk_id] = doc_len

            # Calculate term frequencies
            tf_map: Dict[str, int] = {}
            for t in tokens:
                tf_map[t] = tf_map.get(t, 0) + 1

            for term, count in tf_map.items():
                if term not in self.inverted_index:
                    self.inverted_index[term] = {}
                self.inverted_index[term][chunk.chunk_id] = count

        self.doc_count = len(self.chunks)
        if self.doc_count > 0:
            total_len = sum(self.doc_lengths.values())
            self.avg_doc_len = total_len / self.doc_count
        else:
            self.avg_doc_len = 0.0

        # Precompute IDF for all terms in the vocabulary
        self.idf.clear()
        for term, postings in self.inverted_index.items():
            n_q = len(postings)
            # Okapi BM25 standard IDF with smoothing
            idf_val = math.log(((self.doc_count - n_q + 0.5) / (n_q + 0.5)) + 1.0)
            self.idf[term] = max(0.01, idf_val)  # prevent non-positive idf

    def query(self, query_text: str, top_k: int = 5) -> List[Tuple[Chunk, float]]:
        """Retrieve top-k chunks matching the query ranked by BM25 score."""
        tokens = self.tokenize(query_text)
        if not tokens or self.doc_count == 0 or self.avg_doc_len == 0.0:
            return []

        scores: Dict[str, float] = {}

        for token in tokens:
            if token not in self.inverted_index:
                continue
            term_idf = self.idf.get(token, 0.0)
            postings = self.inverted_index[token]

            for chunk_id, tf in postings.items():
                doc_len = self.doc_lengths.get(chunk_id, 0)
                # BM25 term saturation formula
                denom = tf + self.k1 * (1.0 - self.b + self.b * (doc_len / self.avg_doc_len))
                term_score = term_idf * ((tf * (self.k1 + 1.0)) / denom)
                scores[chunk_id] = scores.get(chunk_id, 0.0) + term_score

        if not scores:
            return []

        # Sort descending by score
        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)[:top_k]
        return [(self.chunks[cid], score) for cid, score in ranked]

    retrieve = query

    def get_chunk(self, chunk_id: str) -> Optional[Chunk]:
        """Direct chunk lookup by identifier."""
        return self.chunks.get(chunk_id)

    def save(self, file_path: Path) -> None:
        """Serialize index to JSON."""
        data = {
            "k1": self.k1,
            "b": self.b,
            "avg_doc_len": self.avg_doc_len,
            "doc_count": self.doc_count,
            "doc_lengths": self.doc_lengths,
            "idf": self.idf,
            "inverted_index": self.inverted_index,
            "chunks": {cid: chunk.model_dump() for cid, chunk in self.chunks.items()},
        }
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, file_path: Path) -> "BM25Index":
        """Deserialize index from JSON."""
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        idx = cls(k1=data["k1"], b=data["b"])
        idx.avg_doc_len = data["avg_doc_len"]
        idx.doc_count = data["doc_count"]
        idx.doc_lengths = data["doc_lengths"]
        idx.idf = data["idf"]
        idx.inverted_index = data["inverted_index"]

        for cid, c_data in data["chunks"].items():
            meta = ChunkMetadata(**c_data["metadata"])
            idx.chunks[cid] = Chunk(chunk_id=c_data["chunk_id"], content=c_data["content"], metadata=meta)

        return idx
