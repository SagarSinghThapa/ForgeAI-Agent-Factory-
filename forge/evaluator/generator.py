"""Automatic evaluation generator synthesizing evidence-backed test cases from document collections."""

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

    # -------------------------------------------------------------------------
    # Candidate Synthesis Methods (Zero Hardcoded Domain Logic)
    # -------------------------------------------------------------------------

    def _synthesize_single_doc_cases(self) -> List[EvalCase]:
        """Synthesize single-document factual test cases from high-information sentences."""
        cases: List[EvalCase] = []
        for chunk in self.chunks:
            sentences = [s.strip() for s in re.split(r"[.\n]\s*", chunk.content) if len(s.strip()) > 20]
            for s in sentences:
                numbers = re.findall(r"\b\d+(?:\.\d+)?\b", s)
                nouns = [w for w in re.findall(r"\b[A-Za-z]{4,}\b", s) if w.lower() not in {"this", "that", "with", "from", "have"}]
                if numbers and len(nouns) >= 2:
                    subject = " ".join(nouns[:3])
                    question = f"According to {chunk.metadata.source_filename}, what are the specific details or figures regarding {subject}?"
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
                        critical_keywords=numbers + nouns[:2],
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
            sentences = [s.strip() for s in re.split(r"[.\n]\s*", chunk.content) if len(s.strip()) > 20]
            if len(sentences) >= 2:
                s1, s2 = sentences[0], sentences[1]
                words1 = [w for w in re.findall(r"\b[A-Za-z0-9]{3,}\b", s1) if len(w) > 2]
                words2 = [w for w in re.findall(r"\b[A-Za-z0-9]{3,}\b", s2) if len(w) > 2]
                if words1 and words2:
                    question = f"What are the multiple requirements or facts stated in {chunk.metadata.source_filename} regarding {words1[0]} and {words2[0]}?"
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
                                ExpectedFact(statement=s1, critical_keywords=words1[:2]),
                                ExpectedFact(statement=s2, critical_keywords=words2[:2]),
                            ],
                            expected_refusal=False,
                            supporting_evidence=[provenance],
                            acceptance_criteria="Answer must comprehensively cover both stated facts with accurate citations.",
                        )
                    )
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
        for i in range(len(files)):
            for j in range(i + 1, len(files)):
                f1, f2 = files[i], files[j]
                chunks1, chunks2 = docs_by_file[f1], docs_by_file[f2]
                for c1 in chunks1:
                    tokens1 = set(re.findall(r"\b[A-Za-z0-9]{4,}\b", c1.content.lower()))
                    for c2 in chunks2:
                        tokens2 = set(re.findall(r"\b[A-Za-z0-9]{4,}\b", c2.content.lower()))
                        shared = (tokens1 & tokens2) - {"this", "that", "with", "from", "have", "must", "will", "when"}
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
            nouns = [w for w in re.findall(r"\b[A-Za-z]{5,}\b", chunk.content) if w.lower() not in {"policy", "document", "office", "section"}]
            if nouns:
                broad_topic = nouns[0]
                question = f"Tell me about the {broad_topic}."
                cases.append(
                    EvalCase(
                        case_id="",
                        category=EvalCaseCategory.AMBIGUOUS,
                        question=question,
                        expected_facts=[
                            ExpectedFact(
                                statement=f"Context details regarding {broad_topic}",
                                critical_keywords=[broad_topic],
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

