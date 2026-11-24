"""Query expansion and polarity detection bridging lexical gaps without heavy infrastructure."""

import re
from typing import Dict, List, Optional, Set, Tuple


class QueryExpander:
    """Enhances queries using dynamic corpus vocabulary matching, sub-token splitting, and polarity detection."""

    NEGATION_WORDS = {
        "no", "not", "never", "none", "neither", "nor", "without", "ineligible",
        "disallowed", "prohibited", "excluded", "exempt", "unsupported", "cannot", "cant",
    }

    PROHIBITION_PATTERNS = [
        re.compile(r"\b(?:not\s+eligible|ineligible|prohibited|not\s+permitted|disallowed|strictly\s+forbidden|shall\s+not|must\s+not)\b", re.IGNORECASE),
        re.compile(r"\b(?:no\s+allowance|zero\s+tolerance|exclusion\s+applies|does\s+not\s+cover)\b", re.IGNORECASE),
    ]

    # Baseline cross-domain synonym seeds
    COMMON_SYNONYMS: Dict[str, List[str]] = {
        "vacation": ["annual", "leave", "holiday", "time", "off"],
        "leave": ["annual", "vacation", "holiday", "absence", "time off"],
        "sick": ["medical", "certificate", "illness", "health", "hospital"],
        "price": ["cost", "unit_price", "rate", "fee", "usd", "amount"],
        "cost": ["price", "unit_price", "expense", "fee", "total"],
        "part": ["component", "spare", "item", "unit", "assembly"],
        "stock": ["inventory", "quantity", "available", "units", "count"],
        "hours": ["schedule", "working", "workday", "overtime", "shift"],
        "weather": ["forecast", "temperature", "wind", "conditions", "climate"],
    }

    def __init__(self, index_vocabulary: Optional[Set[str]] = None):
        """Optionally initialized with the vocabulary of the indexed document corpus."""
        self.vocabulary: Set[str] = set(index_vocabulary) if index_vocabulary else set()

    def update_vocabulary(self, vocab: Set[str]) -> None:
        """Update known corpus vocabulary from an indexed corpus."""
        self.vocabulary.update(vocab)

    def expand_query(self, query: str) -> str:
        """Expand query with dynamic vocabulary matching, sub-token splitting, and synonym expansion."""
        raw_tokens = re.findall(r"\b[a-zA-Z0-9_\-\.]+\b", query.lower())
        expanded_terms: Set[str] = set(raw_tokens)

        for token in raw_tokens:
            # 1. Sub-token splitting (e.g. 'part_number' -> 'part', 'number')
            sub_tokens = re.split(r"[_\-\.]", token)
            for sub in sub_tokens:
                if len(sub) > 2:
                    expanded_terms.add(sub)

            # 2. Baseline synonyms
            if token in self.COMMON_SYNONYMS:
                expanded_terms.update(self.COMMON_SYNONYMS[token])

            # 3. Dynamic unseen corpus vocabulary matching (prefix / substring expansion)
            if self.vocabulary and len(token) >= 3:
                for word in self.vocabulary:
                    # Match if token is prefix or stem of a vocabulary word (e.g. 'inject' -> 'injector')
                    if word.startswith(token) and len(word) <= len(token) + 4:
                        expanded_terms.add(word)
                    elif token.startswith(word) and len(token) <= len(word) + 4:
                        expanded_terms.add(word)

        return " ".join(sorted(expanded_terms))

    def detect_negation(self, query: str) -> bool:
        """Return True if the query contains negative polarity or exclusion markers."""
        tokens = set(re.findall(r"\b[a-zA-Z]+\b", query.lower()))
        return bool(tokens.intersection(self.NEGATION_WORDS))

    def is_prohibition_statement(self, text: str) -> bool:
        """Check if a text excerpt states an explicit prohibition or exclusion rather than a permission."""
        for pattern in self.PROHIBITION_PATTERNS:
            if pattern.search(text):
                return True
        return False

    def classify_statement_polarity(self, text: str) -> str:
        """Classify whether document excerpt represents a PERMISSION, PROHIBITION, or NEUTRAL fact."""
        if self.is_prohibition_statement(text):
            return "PROHIBITION"
        if any(w in text.lower() for w in ["entitled", "eligible", "granted", "permitted", "allowance is", "authorized", "receive", "provided", "benefit"]):
            return "PERMISSION"
        return "NEUTRAL"
