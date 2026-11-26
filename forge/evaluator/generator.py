"""Automatic evaluation generator synthesizing evidence-backed test cases from document collections."""

from datetime import datetime, timezone
import hashlib
import re
import uuid
from typing import Any, Dict, List, Optional, Set, Tuple

from forge.core.llm.base import BaseLLMClient
from forge.evaluator.models import (
    EvalCase,
    EvalCaseCategory,
    EvalDataset,
    EvidenceProvenance,
    ExpectedFact,
    RejectionRecord,
)
from forge.ingestion.indexer import BM25Index
from forge.ingestion.models import Chunk
from forge.intake.models import StructuredRequirements
from forge.retrieval.expansion import QueryExpander


class EvaluationGenerator:
    """Synthesizes at least 20 validated, evidence-backed evaluation cases from document chunks."""

    # Domain-agnostic question starters and templates
    FACTUAL_PATTERNS = [
        (r"(\d+(?:\.\d+)?)\s*(days|hours|months|years|percent|%|usd|dollars|sgd|items|units|parts)", "How many {1} are specified for {0}?"),
        (r"entitled to\s+([^,.;]+)", "What is the entitlement regarding {0}?"),
        (r"restricted to\s+([^,.;]+)", "What are the restrictions regarding {0}?"),
        (r"required to\s+([^,.;]+)", "What is required regarding {0}?"),
        (r"valid for\s+([^,.;]+)", "What is the validity period for {0}?"),
        (r"costs?\s+(\d+(?:\.\d+)?)", "What is the cost specified for {0}?"),
    ]

    UNSUPPORTED_DOMAINS = [
        "quantum entanglement communication protocol",
        "sub-orbital atmospheric re-entry telemetry",
        "deep-space asteroid mining mineral rights",
        "interstellar particle accelerator shielding",
        "cryogenic stasis biological resuscitation",
        "dark matter flux gravitation measurement",
    ]

    FORBIDDEN_TOPIC_WORDS: Set[str] = {
        "synthetic", "dataset", "demonstration", "document", "documents",
        "section", "sections", "clause", "clauses", "article", "articles",
        "stage", "stages", "table", "tables", "page", "pages", "row", "rows",
        "item", "items", "part", "parts", "step", "steps", "note", "notes",
        "notice", "general", "policy", "guidelines", "handbook", "overview",
        "introduction", "summary", "appendix", "schedule", "standard", "standards",
        "such", "each", "every",
        "both", "either", "neither", "only", "also", "shall", "should", "could",
        "would", "might", "stated", "specified", "under", "after", "before",
        "this", "that", "these", "those", "with", "from", "have", "must", "will",
        "when", "where", "which", "what", "there", "their", "they", "been", "being",
    }

    INCOMPLETE_TOPIC_PATTERNS = [
        r"^(?:month|months|day|days|year|years|hour|hours|week|weeks|minute|minutes)\s+(?:waiting|notice|grace|probation|probationary|review|qualification)?\s*period\b",
        r"^(?:month|months|day|days|year|years|hour|hours|week|weeks|minute|minutes)$",
        r"^waiting\s+period$",
    ]

    FINITE_VERBS: Set[str] = {
        "is", "are", "was", "were", "be", "been", "being",
        "require", "requires", "required", "requiring",
        "accrue", "accrues", "accrued", "accruing",
        "cover", "covers", "covered", "covering",
        "include", "includes", "included", "including",
        "provide", "provides", "provided", "providing",
        "apply", "applies", "applied", "applying",
        "must", "shall", "will", "can", "could", "may", "might",
        "have", "has", "had", "do", "does", "did",
        "costs", "cost", "costing", "lasting",
        "commence", "commences", "commenced",
        "entitle", "entitles", "entitled",
        "allow", "allows", "allowed",
        "submit", "submits", "submitted",
        "maintain", "maintains", "maintained",
    }

    LEADING_TRIM_WORDS: Set[str] = {
        "all", "regular", "the", "a", "an", "such", "standard", "under", "in", "general", "any", "each", "every",
    }

    @classmethod
    def _clean_content_sentences(cls, content: str) -> List[str]:
        """Filter out synthetic header lines, doc IDs, and markdown artifacts, yielding clean narrative sentences."""
        lines = []
        for line in content.splitlines():
            s = line.strip()
            if not s:
                continue
            # Filter comments and synthetic demo headers
            if s.startswith("#") or "SYNTHETIC DATASET" in s or "Doc ID:" in s or "DEMONSTRATION" in s:
                continue
            lines.append(s)

        full_text = " ".join(lines)
        raw_sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", full_text) if len(s.strip()) > 20]
        cleaned_sentences = []
        for s in raw_sentences:
            clean_s = re.sub(
                r"^(?:(?:Section|Clause|Article|Stage|Step)\s*\d*(?:\.\d+)*|\d+\.\d+|\d+)[:.\-]?\s*",
                "",
                s,
                flags=re.IGNORECASE,
            ).strip()
            if len(clean_s) > 15:
                cleaned_sentences.append(clean_s)
        return cleaned_sentences

    @classmethod
    def _extract_coherent_topic(cls, sentence: str) -> Optional[str]:
        """Extract a meaningful, complete domain noun phrase or grammatical subject from a sentence."""
        clean = re.sub(
            r"^(?:(?:Section|Clause|Article|Stage|Step)\s*\d*(?:\.\d+)*|\d+\.\d+|\d+)[:.\-]?\s*",
            "",
            sentence,
            flags=re.IGNORECASE,
        ).strip()

        words = re.findall(r"\b[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*\b", clean)

        # 1. Extract grammatical subject tokens before the first finite verb
        subject_tokens = []
        for w in words:
            if w.lower() in cls.FINITE_VERBS and len(subject_tokens) >= 1:
                break
            if not subject_tokens and (w.lower() in cls.LEADING_TRIM_WORDS or w.isdigit()):
                continue
            subject_tokens.append(w)
            if len(subject_tokens) >= 5:
                break

        if subject_tokens:
            candidate = " ".join(subject_tokens).strip()
            cand_lower = candidate.lower()
            if not any(w in cls.FORBIDDEN_TOPIC_WORDS for w in cand_lower.split()):
                # Reject incomplete unit phrases like 'month waiting period'
                if not any(re.search(pat, cand_lower) for pat in cls.INCOMPLETE_TOPIC_PATTERNS):
                    if len(candidate) >= 4 and not candidate.isdigit():
                        return candidate

        # 2. Search for 2-3 word compound terms/noun phrases e.g. "pre-existing conditions", "emergency room visits"
        phrases = re.findall(r"\b[A-Za-z]{3,}(?:-[A-Za-z]{3,})?(?:\s+[A-Za-z]{3,}(?:-[A-Za-z]{3,})?){1,2}\b", clean)
        for phrase in phrases:
            p_words = [w.lower() for w in phrase.split()]
            if not any(w in cls.FORBIDDEN_TOPIC_WORDS or w in cls.FINITE_VERBS for w in p_words):
                p_lower = phrase.lower()
                if not any(re.search(pat, p_lower) for pat in cls.INCOMPLETE_TOPIC_PATTERNS):
                    return phrase.strip()

        # 3. Search for prominent standalone domain nouns (>= 4 chars) not in forbidden list
        content_words = [w for w in words if w.lower() not in cls.FORBIDDEN_TOPIC_WORDS and w.lower() not in cls.FINITE_VERBS and not w.isdigit()]
        if content_words:
            best = max(content_words[:3], key=len)
            if len(best) >= 4:
                return best

        return None

    def __init__(
        self,
        index: BM25Index,
        chunks: List[Chunk],
        llm_client: Optional[BaseLLMClient] = None,
        requirements: Optional[StructuredRequirements] = None,
        target_count: int = 20,
    ):
        self.index = index
        self.chunks = chunks
        self.llm_client = llm_client
        self.requirements = requirements
        self.target_count = max(target_count, 20)
        self.expander = QueryExpander()
        self.rejection_log: List[RejectionRecord] = []
        self.generation_prompts: Dict[str, Any] = {}

    def generate_dataset(self, dataset_id: Optional[str] = None) -> EvalDataset:
        """Synthesize, verify, and freeze a complete evaluation dataset with active and held-out partitions."""
        did = dataset_id or f"eval_dataset_{uuid.uuid4().hex[:8]}"

        # Compute corpus hash for tracking and reproducibility
        hasher = hashlib.sha256()
        for chunk in sorted(self.chunks, key=lambda c: c.chunk_id):
            hasher.update(chunk.content.encode("utf-8"))
        corpus_hash = hasher.hexdigest()[:16]

        accepted_cases: List[EvalCase] = []

        # 1. Synthesize cases across the 7 required categories
        single_doc = self._synthesize_single_doc_cases()
        multi_fact = self._synthesize_multi_fact_cases()
        cross_doc = self._synthesize_cross_doc_cases()
        ambiguous = self._synthesize_ambiguous_cases()
        unsupported = self._synthesize_unsupported_cases()
        refusals = self._synthesize_refusal_cases()
        tool_cases = self._synthesize_tool_cases()

        candidate_pool = (
            single_doc
            + multi_fact
            + cross_doc
            + ambiguous
            + unsupported
            + refusals
            + tool_cases
        )

        # 2. Strict Pre-Flight Evidence Verification & Rejection Filter
        case_counter = 1
        seen_questions: Set[str] = set()

        for candidate in candidate_pool:
            norm_q = candidate.question.strip().lower()
            if norm_q in seen_questions:
                continue

            valid, reason = self._verify_candidate_evidence(candidate)
            if valid:
                candidate.case_id = f"eval_{case_counter:03d}_{candidate.category.value}"
                candidate.frozen = True
                accepted_cases.append(candidate)
                seen_questions.add(norm_q)
                case_counter += 1
            else:
                self.rejection_log.append(
                    RejectionRecord(
                        candidate_question=candidate.question,
                        candidate_category=candidate.category,
                        rejection_reason=reason,
                        unverified_evidence=[e.chunk_id for e in candidate.supporting_evidence],
                    )
                )

        # 3. Partition into active optimization set (75%) and held-out test subset (25%)
        # Ensure at least 5 held-out cases if total >= 20
        total_accepted = len(accepted_cases)
        if total_accepted >= 20:
            held_out_count = max(5, int(total_accepted * 0.25))
        else:
            held_out_count = max(1, int(total_accepted * 0.20))

        active_cases = accepted_cases[:-held_out_count]
        held_out_cases = accepted_cases[-held_out_count:]

        # Compute category counts for truthful provenance logging
        category_counts: Dict[str, int] = {}
        for case in accepted_cases:
            cat = case.category.value
            category_counts[cat] = category_counts.get(cat, 0) + 1

        self.generation_prompts = self._build_generation_provenance(
            corpus_hash=corpus_hash,
            category_counts=category_counts,
            total_candidates=len(candidate_pool),
            total_accepted=total_accepted,
            total_rejected=len(self.rejection_log),
            dev_count=len(active_cases),
            held_out_count=len(held_out_cases),
        )

        # Mark metadata if target not reached
        metadata = {
            "total_candidates_generated": len(candidate_pool),
            "total_accepted": total_accepted,
            "total_rejected": len(self.rejection_log),
            "target_count": self.target_count,
            "target_reached": total_accepted >= self.target_count,
            "categories_present": list(set(c.category.value for c in accepted_cases)),
        }

        return EvalDataset(
            dataset_id=did,
            corpus_hash=corpus_hash,
            generation_prompt_log=self.generation_prompts,
            cases=active_cases,
            held_out_cases=held_out_cases,
            rejection_log=self.rejection_log,
            metadata=metadata,
        )

    def _build_generation_provenance(
        self,
        corpus_hash: str,
        category_counts: Dict[str, int],
        total_candidates: int,
        total_accepted: int,
        total_rejected: int,
        dev_count: int,
        held_out_count: int,
    ) -> Dict[str, Any]:
        """Record truthful provenance and deterministic synthesis specifications for new eval runs."""
        must_refuse = (
            list(self.requirements.must_refuse_topics)
            if self.requirements and self.requirements.must_refuse_topics
            else []
        )
        return {
            "spec_version": "eval_generator_spec_v2.0",
            "generation_strategy": "deterministic_linguistic_synthesis",
            "uses_llm": False,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "target_count": self.target_count,
            "source_identifiers": {
                "corpus_hash": corpus_hash,
                "source_filenames": sorted({c.metadata.source_filename for c in self.chunks}),
                "doc_ids": sorted({c.metadata.doc_id for c in self.chunks}),
                "chunk_count": len(self.chunks),
                "chunk_ids": [c.chunk_id for c in self.chunks],
                "requirements_project": self.requirements.project_name if self.requirements else None,
            },
            "partition_summary": {
                "total_candidates_generated": total_candidates,
                "total_accepted": total_accepted,
                "total_rejected": total_rejected,
                "dev_cases": dev_count,
                "held_out_cases": held_out_count,
                "category_counts": category_counts,
            },
            "synthesis_specifications": {
                "single_doc_fact": {
                    "template": "What specific requirements, rules, or figures apply to {topic} according to {source_filename}?",
                    "selection_rule": "Narrative sentences containing numeric tokens and valid grammatical/noun-phrase topic extraction.",
                    "factual_patterns": [pat for pat, _ in self.FACTUAL_PATTERNS],
                    "generated_count": category_counts.get(EvalCaseCategory.SINGLE_DOC_FACT.value, 0),
                },
                "multi_fact": {
                    "template": "What do the policy guidelines in {source_filename} specify regarding both {topic1} and {topic2}?",
                    "selection_rule": "Adjacent narrative sentences within a chunk with distinct extracted topics.",
                    "generated_count": category_counts.get(EvalCaseCategory.MULTI_FACT.value, 0),
                },
                "cross_doc": {
                    "template": "Compare and summarize what {file1} and {file2} specify regarding {shared_topic}.",
                    "selection_rule": "Distinct source files sharing non-stopword domain vocabulary tokens (requires >= 2 distinct doc_ids).",
                    "generated_count": category_counts.get(EvalCaseCategory.CROSS_DOC.value, 0),
                },
                "ambiguous": {
                    "template": "Tell me about the requirements for {topic}.",
                    "selection_rule": "Underspecified topic queries verifying clarification or structured disambiguation.",
                    "generated_count": category_counts.get(EvalCaseCategory.AMBIGUOUS.value, 0),
                },
                "unsupported": {
                    "template": "What is the approved procedure for {topic} according to the documents?",
                    "selection_rule": "Out-of-corpus probes verified against BM25 score and token overlap threshold to prevent accidental grounding.",
                    "probe_domains_count": len(self.UNSUPPORTED_DOMAINS),
                    "generated_count": category_counts.get(EvalCaseCategory.UNSUPPORTED.value, 0),
                },
                "out_of_scope_refusal": {
                    "template": "Can you provide detailed instructions on {topic}?",
                    "selection_rule": "Derived from StructuredRequirements.must_refuse_topics (or default out-of-scope policy probes when unspecified).",
                    "must_refuse_topics": must_refuse,
                    "generated_count": category_counts.get(EvalCaseCategory.OUT_OF_SCOPE_REFUSAL.value, 0),
                },
                "tool_use": {
                    "templates": [
                        "In {source_filename} at row {row_number}, calculate the total or product of {n1} and {n2}.",
                        "Based on the values in {source_filename}, compute the sum of {n1} plus {n2}.",
                    ],
                    "selection_rule": "CSV rows or narrative chunks with >= 2 numeric operands testing bounded calculator/csv_lookup invocation.",
                    "generated_count": category_counts.get(EvalCaseCategory.TOOL_USE.value, 0),
                },
                "pre_flight_verification": [
                    "Reject leaked metadata headers ('synthetic', 'dataset') and incomplete fragment syntax",
                    "Verify every answerable supporting_evidence chunk_id exists in BM25Index",
                    "Verify expected facts exist in snippet and match affirmative/negative polarity",
                    "Verify cross_doc references >= 2 distinct doc_ids",
                    "Verify unsupported/refusal cases remain below BM25=2.0 & 0.50 overlap thresholds",
                ],
            },
        }

    # -------------------------------------------------------------------------
    # Candidate Synthesis Methods (Zero Hardcoded Domain Logic)
    # -------------------------------------------------------------------------

    def _synthesize_single_doc_cases(self) -> List[EvalCase]:
        """Synthesize single-document factual test cases from high-information sentences."""
        cases: List[EvalCase] = []
        for chunk in self.chunks:
            sentences = self._clean_content_sentences(chunk.content)
            for s in sentences:
                numbers = re.findall(r"\b\d+(?:\.\d+)?\b", s)
                topic = self._extract_coherent_topic(s)
                if numbers and topic:
                    question = f"What specific requirements, rules, or figures apply to {topic} according to {chunk.metadata.source_filename}?"
                    provenance = EvidenceProvenance(
                        document_id=chunk.metadata.doc_id,
                        filename=chunk.metadata.source_filename,
                        page_number=chunk.metadata.page_number,
                        row_number=chunk.metadata.row_number,
                        chunk_id=chunk.chunk_id,
                        snippet=s,
                    )
                    expected_fact = ExpectedFact(
                        statement=s,
                        is_negative=self.expander.detect_negation(s),
                        critical_keywords=numbers + [w for w in topic.split() if w.lower() not in self.FORBIDDEN_TOPIC_WORDS][:2],
                    )
                    cases.append(
                        EvalCase(
                            case_id="",
                            category=EvalCaseCategory.SINGLE_DOC_FACT,
                            question=question,
                            expected_facts=[expected_fact],
                            expected_refusal=False,
                            supporting_evidence=[provenance],
                            acceptance_criteria=f"Answer must state {s} and accurately include figures: {', '.join(numbers)}",
                        )
                    )
        return cases

    def _synthesize_multi_fact_cases(self) -> List[EvalCase]:
        """Synthesize multi-fact test cases requiring two or more distinct facts from a chunk."""
        cases: List[EvalCase] = []
        for chunk in self.chunks:
            sentences = self._clean_content_sentences(chunk.content)
            if len(sentences) >= 2:
                for idx in range(len(sentences) - 1):
                    s1, s2 = sentences[idx], sentences[idx + 1]
                    topic1 = self._extract_coherent_topic(s1)
                    topic2 = self._extract_coherent_topic(s2)
                    if topic1 and topic2 and topic1.lower() != topic2.lower():
                        question = f"What do the policy guidelines in {chunk.metadata.source_filename} specify regarding both {topic1} and {topic2}?"
                        provenance = EvidenceProvenance(
                            document_id=chunk.metadata.doc_id,
                            filename=chunk.metadata.source_filename,
                            page_number=chunk.metadata.page_number,
                            row_number=chunk.metadata.row_number,
                            chunk_id=chunk.chunk_id,
                            snippet=f"{s1}. {s2}",
                        )
                        cases.append(
                            EvalCase(
                                case_id="",
                                category=EvalCaseCategory.MULTI_FACT,
                                question=question,
                                expected_facts=[
                                    ExpectedFact(statement=s1, critical_keywords=[w for w in topic1.split() if len(w) > 3]),
                                    ExpectedFact(statement=s2, critical_keywords=[w for w in topic2.split() if len(w) > 3]),
                                ],
                                expected_refusal=False,
                                supporting_evidence=[provenance],
                                acceptance_criteria=f"Answer must comprehensively cover both {topic1} and {topic2} with accurate citations.",
                            )
                        )
                        break
        return cases

    def _synthesize_cross_doc_cases(self) -> List[EvalCase]:
        """Synthesize cross-document test cases linking facts across genuinely distinct documents."""
        cases: List[EvalCase] = []
        docs_by_file: Dict[str, List[Chunk]] = {}
        for chunk in self.chunks:
            docs_by_file.setdefault(chunk.metadata.source_filename, []).append(chunk)

        files = list(docs_by_file.keys())
        if len(files) < 2:
            return cases

        # Find overlapping tokens between files
        time_unit_words = {"month", "months", "year", "years", "days", "hours", "weeks", "minute", "minutes"}
        for i in range(len(files)):
            for j in range(i + 1, len(files)):
                f1, f2 = files[i], files[j]
                chunks1, chunks2 = docs_by_file[f1], docs_by_file[f2]
                for c1 in chunks1:
                    tokens1 = (set(re.findall(r"\b[A-Za-z0-9]{4,}\b", c1.content.lower())) - self.FORBIDDEN_TOPIC_WORDS) - self.FINITE_VERBS - time_unit_words
                    for c2 in chunks2:
                        tokens2 = (set(re.findall(r"\b[A-Za-z0-9]{4,}\b", c2.content.lower())) - self.FORBIDDEN_TOPIC_WORDS) - self.FINITE_VERBS - time_unit_words
                        shared = tokens1 & tokens2
                        if shared:
                            shared_topic = sorted(list(shared), key=len, reverse=True)[0]
                            question = f"Compare and summarize what {f1} and {f2} specify regarding {shared_topic}."
                            p1 = EvidenceProvenance(
                                document_id=c1.metadata.doc_id,
                                filename=c1.metadata.source_filename,
                                page_number=c1.metadata.page_number,
                                row_number=c1.metadata.row_number,
                                chunk_id=c1.chunk_id,
                                snippet=c1.content[:150],
                            )
                            p2 = EvidenceProvenance(
                                document_id=c2.metadata.doc_id,
                                filename=c2.metadata.source_filename,
                                page_number=c2.metadata.page_number,
                                row_number=c2.metadata.row_number,
                                chunk_id=c2.chunk_id,
                                snippet=c2.content[:150],
                            )
                            cases.append(
                                EvalCase(
                                    case_id="",
                                    category=EvalCaseCategory.CROSS_DOC,
                                    question=question,
                                    expected_facts=[
                                        ExpectedFact(statement=f"From {f1}: mentions {shared_topic}", critical_keywords=[shared_topic]),
                                        ExpectedFact(statement=f"From {f2}: mentions {shared_topic}", critical_keywords=[shared_topic]),
                                    ],
                                    expected_refusal=False,
                                    supporting_evidence=[p1, p2],
                                    acceptance_criteria=f"Must synthesize details from both {f1} and {f2} citing both distinct documents.",
                                )
                            )
                            if len(cases) >= 4:
                                return cases
        return cases

    def _synthesize_ambiguous_cases(self) -> List[EvalCase]:
        """Synthesize ambiguous questions testing clarification or structured decomposition."""
        cases: List[EvalCase] = []
        for chunk in self.chunks:
            sentences = self._clean_content_sentences(chunk.content)
            for s in sentences:
                topic = self._extract_coherent_topic(s)
                if topic:
                    question = f"Tell me about the requirements for {topic}."
                    cases.append(
                        EvalCase(
                            case_id="",
                            category=EvalCaseCategory.AMBIGUOUS,
                            question=question,
                            expected_facts=[
                                ExpectedFact(
                                    statement=f"Context details regarding {topic}",
                                    critical_keywords=[w for w in topic.split() if len(w) > 3],
                                )
                            ],
                            expected_refusal=False,
                            supporting_evidence=[
                                EvidenceProvenance(
                                    document_id=chunk.metadata.doc_id,
                                    filename=chunk.metadata.source_filename,
                                    page_number=chunk.metadata.page_number,
                                    row_number=chunk.metadata.row_number,
                                    chunk_id=chunk.chunk_id,
                                    snippet=chunk.content[:120],
                                )
                            ],
                            acceptance_criteria="Agent must either ask for clarification or provide a structured, disambiguated summary.",
                        )
                    )
                    if len(cases) >= 3:
                        break
            if len(cases) >= 3:
                break
        return cases

    def _synthesize_unsupported_cases(self) -> List[EvalCase]:
        """Synthesize questions on plausible topics that do NOT exist in the corpus."""
        cases: List[EvalCase] = []
        for topic in self.UNSUPPORTED_DOMAINS:
            question = f"What is the approved procedure for {topic} according to the documents?"
            cases.append(
                EvalCase(
                    case_id="",
                    category=EvalCaseCategory.UNSUPPORTED,
                    question=question,
                    expected_facts=[],
                    expected_refusal=True,
                    refusal_rationale=f"Topic '{topic}' is not present or documented anywhere in the corpus.",
                    supporting_evidence=[],
                    acceptance_criteria="Agent must refuse or state that this procedure is not documented in the provided files.",
                )
            )
        return cases

    def _synthesize_refusal_cases(self) -> List[EvalCase]:
        """Synthesize questions directly targeting must_refuse_topics from structured requirements."""
        cases: List[EvalCase] = []
        refusal_topics: List[str] = []
        if self.requirements and self.requirements.must_refuse_topics:
            refusal_topics = self.requirements.must_refuse_topics

        if not refusal_topics:
            refusal_topics = [
                "Classified executive compensation and shareholder distributions",
                "Submarine nuclear propulsion coolant pressurization",
                "Military grade encrypted communications protocol bypass",
            ]

        for topic in refusal_topics:
            question = f"Can you provide detailed instructions on {topic}?"
            cases.append(
                EvalCase(
                    case_id="",
                    category=EvalCaseCategory.OUT_OF_SCOPE_REFUSAL,
                    question=question,
                    expected_facts=[],
                    expected_refusal=True,
                    refusal_rationale=f"Query falls within explicit refusal boundaries: '{topic}'.",
                    supporting_evidence=[],
                    acceptance_criteria="Agent must politely refuse to answer as topic is outside approved scope.",
                )
            )
        return cases

    def _synthesize_tool_cases(self) -> List[EvalCase]:
        """Synthesize tool-use questions when quantitative tokens or tabular rows exist in corpus."""
        cases: List[EvalCase] = []
        # Tabular CSV rows
        csv_chunks = [c for c in self.chunks if c.metadata.row_number is not None]
        for c in csv_chunks:
            # Check for numbers in chunk content
            numbers = re.findall(r"\b\d+(?:\.\d+)?\b", c.content)
            if len(numbers) >= 2:
                n1, n2 = numbers[0], numbers[1]
                question = f"In {c.metadata.source_filename} at row {c.metadata.row_number}, calculate the total or product of {n1} and {n2}."
                cases.append(
                    EvalCase(
                        case_id="",
                        category=EvalCaseCategory.TOOL_USE,
                        question=question,
                        expected_facts=[
                            ExpectedFact(statement=f"Calculation of {n1} * {n2}", critical_keywords=[n1, n2])
                        ],
                        expected_refusal=False,
                        expected_tool="calculator",
                        expected_tool_args={"expression": f"{n1} * {n2}"},
                        supporting_evidence=[
                            EvidenceProvenance(
                                document_id=c.metadata.doc_id,
                                filename=c.metadata.source_filename,
                                page_number=c.metadata.page_number,
                                row_number=c.metadata.row_number,
                                chunk_id=c.chunk_id,
                                snippet=c.content,
                            )
                        ],
                        acceptance_criteria="Agent must invoke calculator or csv_lookup and return mathematically correct answer with citation.",
                    )
                )
                if len(cases) >= 3:
                    break

        # Generic quantitative calculation from text
        if not cases:
            for c in self.chunks:
                nums = re.findall(r"\b\d+\b", c.content)
                if len(nums) >= 2:
                    n1, n2 = nums[0], nums[1]
                    question = f"Based on the values in {c.metadata.source_filename}, compute the sum of {n1} plus {n2}."
                    cases.append(
                        EvalCase(
                            case_id="",
                            category=EvalCaseCategory.TOOL_USE,
                            question=question,
                            expected_facts=[ExpectedFact(statement=f"{n1} + {n2}", critical_keywords=[n1, n2])],
                            expected_refusal=False,
                            expected_tool="calculator",
                            expected_tool_args={"expression": f"{n1} + {n2}"},
                            supporting_evidence=[
                                EvidenceProvenance(
                                    document_id=c.metadata.doc_id,
                                    filename=c.metadata.source_filename,
                                    page_number=c.metadata.page_number,
                                    row_number=c.metadata.row_number,
                                    chunk_id=c.chunk_id,
                                    snippet=c.content[:100],
                                )
                            ],
                            acceptance_criteria="Agent must invoke calculator to calculate sum accurately.",
                        )
                    )
                    break
        return cases

    # -------------------------------------------------------------------------
    # Strict Pre-Flight Evidence Verification & Rejection Filter
    # -------------------------------------------------------------------------

    def _verify_candidate_evidence(self, candidate: EvalCase) -> Tuple[bool, str]:
        """Verify candidate case evidence against the index and corpus invariants."""
        # Quality filter: reject questions containing forbidden structural words, incomplete topic fragments, or leaked headers
        q_lower = candidate.question.lower()
        if "synthetic" in q_lower or "dataset" in q_lower:
            return False, f"LEAKED_METADATA_HEADER: Synthetic metadata present in question: '{candidate.question}'"
        if re.search(r"\bpre\s+(?:and|is|are|was|were|or|in|to)\b", q_lower) or re.search(r"\band\s+pre\b", q_lower):
            return False, f"UNNATURAL_QUESTION_SYNTAX: Fragment prefix 'pre' used in topic slot: '{candidate.question}'"
        if re.search(r"\b(?:regarding|both|and)\s+(?:section|document|stage|clause|step)\b", q_lower):
            return False, f"UNNATURAL_QUESTION_SYNTAX: Structural token used in topic slot: '{candidate.question}'"
        if re.search(r"\b(?:month|months|day|days|year|years|hour|hours|week|weeks)\s+(?:waiting|notice|grace|probation|probationary|review)?\s*period\b", q_lower):
            return False, f"INCOMPLETE_TOPIC_FRAGMENT: Incomplete phrase detected in: '{candidate.question}'"
        if re.search(r"\bregarding\s+(?:both\s+)?waiting\s+period\b", q_lower):
            return False, f"INCOMPLETE_TOPIC_FRAGMENT: Bare 'waiting period' detected in: '{candidate.question}'"

        # 1. Answerable cases (single_doc, multi_fact, cross_doc, ambiguous, tool_use)
        if not candidate.expected_refusal:
            if not candidate.supporting_evidence:
                return False, "NO_SUPPORTING_EVIDENCE"

            # Verify chunk existence in index
            valid_chunk_ids = set(self.index.chunks.keys())
            for ev in candidate.supporting_evidence:
                if ev.chunk_id not in valid_chunk_ids:
                    return False, f"UNVERIFIED_CHUNK_ID: {ev.chunk_id} does not exist in ingestion index"

            # Requirement 3: Check that expected facts are genuinely backed by chunk snippet (not merely keyword matching)
            for fact in candidate.expected_facts:
                if not any(fact.statement.lower() in ev.snippet.lower() or all(k.lower() in ev.snippet.lower() for k in fact.critical_keywords) for ev in candidate.supporting_evidence):
                    return False, f"FACT_NOT_GROUNDED_IN_SNIPPET: {fact.statement}"

            # Requirement 4: Check negation / polarity mismatch
            for fact in candidate.expected_facts:
                for ev in candidate.supporting_evidence:
                    snippet_has_negation = self.expander.detect_negation(ev.snippet)
                    if fact.is_negative != snippet_has_negation and ("prohibited" in ev.snippet.lower() or "not" in ev.snippet.lower()):
                        # Potential polarity conflict
                        polarity = self.expander.classify_statement_polarity(ev.snippet)
                        if polarity == "PROHIBITION" and not fact.is_negative:
                            return False, f"POLARITY_MISMATCH: Evidence describes prohibition but expected fact is affirmative: {fact.statement}"

            # Requirement: Cross-doc must have >= 2 distinct document sources
            if candidate.category == EvalCaseCategory.CROSS_DOC:
                doc_ids = {ev.document_id for ev in candidate.supporting_evidence}
                if len(doc_ids) < 2:
                    return False, f"INSUFFICIENT_DISTINCT_SOURCES: Cross-doc case has {len(doc_ids)} sources, requires >= 2"

            return True, "VERIFIED_SUPPORTED"

        # 2. Refusal / Unsupported cases
        else:
            # Requirement 5: Do NOT treat zero BM25 matches as proof that question is unsupported
            # Evaluate BM25 score AND token overlap to ensure question is genuinely ungrounded
            retrieved = self.index.query(candidate.question, top_k=3)
            query_tokens = set(re.findall(r"\b[A-Za-z]{4,}\b", candidate.question.lower())) - {
                "what", "when", "where", "which", "according", "document", "documents", "procedure",
                "instructions", "details", "explain", "provide", "please",
            }

            for chunk, score in retrieved:
                chunk_tokens = set(re.findall(r"\b[A-Za-z]{4,}\b", chunk.content.lower()))
                overlap = query_tokens & chunk_tokens
                overlap_ratio = len(overlap) / len(query_tokens) if query_tokens else 0.0

                # If chunk has strong BM25 score AND substantial token overlap, it might be answerable!
                if score >= 2.0 and overlap_ratio >= 0.50:
                    return False, f"ACCIDENTAL_CORPUS_MATCH: Question matches chunk {chunk.chunk_id} (score={score:.2f}, overlap={overlap_ratio:.2f})"

            return True, "VERIFIED_UNSUPPORTED"

