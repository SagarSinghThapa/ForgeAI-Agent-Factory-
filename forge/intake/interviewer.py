"""Intake interviewer analyzing briefs and documents to generate <= 5 questions and synthesize requirements."""

import json
import re
from typing import Any, Dict, List, Optional

from forge.core.llm.base import BaseLLMClient, extract_json_payload
from forge.core.logging import get_logger
from forge.intake.models import (
    ClarificationQuestion,
    ClarificationAnswer,
    StructuredRequirements,
)

logger = get_logger("forge.intake.interviewer")


class IntakeInterviewer:
    """Interviews the user or applies unattended defaults to synthesize structured requirements."""

    MAX_QUESTIONS_CEILING = 5

    def __init__(
        self,
        llm_client: Optional[BaseLLMClient] = None,
        max_questions: int = MAX_QUESTIONS_CEILING,
    ):
        self.llm_client = llm_client
        self.max_questions = min(max_questions, self.MAX_QUESTIONS_CEILING)

    def generate_questions(
        self, brief: str, documents_summary: str
    ) -> List[ClarificationQuestion]:
        """Analyze brief and documents, formulating at most 5 clarifying questions with safe defaults."""
        # 1. Attempt LLM generation if client is available
        if self.llm_client:
            try:
                questions = self._generate_questions_llm(brief, documents_summary)
                if questions:
                    filtered = self._filter_redundant_questions(questions, brief)
                    return filtered[: self.max_questions]
            except Exception as e:
                logger.warning(f"LLM question generation failed, using deterministic fallback: {e}")

        # 2. Deterministic fallback question generation
        questions = self._generate_questions_fallback(brief, documents_summary)
        filtered = self._filter_redundant_questions(questions, brief)
        return filtered[: self.max_questions]

    def _questions_prompts(self, brief: str, documents_summary: str) -> tuple[str, str]:
        system_prompt = (
            "You are a Principal AI Requirements Architect for ForgeAI.\n"
            "Your task is to analyze the business brief and document collection summary to formulate "
            "between 2 and 5 (STRICTLY MAXIMUM 5) targeted clarifying questions.\n"
            "CRITICAL RULES:\n"
            "1. DO NOT ask questions whose answers are already clearly stated in the brief.\n"
            "2. Focus only on critical ambiguities in: scope, audience, tone, refusal boundaries, or operational policies.\n"
            "3. For every question, provide a safe, conservative default answer suitable for unattended execution.\n"
            "4. Respond ONLY with a valid JSON array of objects with keys: "
            "'question_id', 'question', 'rationale', 'default_answer', 'category' "
            "(category must be one of: scope, audience, tone, refusals, operational)."
        )
        user_prompt = (
            f"<business_brief>\n{brief}\n</business_brief>\n\n"
            f"<document_summary>\n{documents_summary}\n</document_summary>\n\n"
            "Generate at most 5 clarification questions in JSON format."
        )
        return system_prompt, user_prompt

    def _parse_questions_payload(self, response_text: str) -> List[ClarificationQuestion]:
        payload = extract_json_payload(response_text)
        if isinstance(payload, list):
            items = payload
        elif isinstance(payload, dict) and "questions" in payload:
            items = payload["questions"]
        else:
            return []

        parsed_questions: List[ClarificationQuestion] = []
        allowed_categories = {"scope", "audience", "tone", "refusals", "operational"}
        for idx, item in enumerate(items[: self.max_questions], 1):
            if not isinstance(item, dict):
                continue
            normalized = dict(item)
            qid = normalized.get("question_id")
            if isinstance(qid, int):
                normalized["question_id"] = f"q{qid}"
            elif qid is None:
                normalized["question_id"] = f"q{idx}"
            else:
                normalized["question_id"] = str(qid)

            cat = str(normalized.get("category", "scope")).strip().lower()
            if cat == "refusal":
                cat = "refusals"
            normalized["category"] = cat if cat in allowed_categories else "scope"
            try:
                parsed_questions.append(ClarificationQuestion(**normalized))
            except Exception:
                continue
        return parsed_questions

    def _generate_questions_llm(
        self, brief: str, documents_summary: str
    ) -> List[ClarificationQuestion]:
        """Prompt LLM synchronously for targeted clarification questions (CLI/sync callers)."""
        system_prompt, user_prompt = self._questions_prompts(brief, documents_summary)
        assert self.llm_client is not None
        response_text = self.llm_client.generate(prompt=user_prompt, system_prompt=system_prompt)
        return self._parse_questions_payload(response_text)

    async def _generate_questions_llm_async(
        self, brief: str, documents_summary: str
    ) -> List[ClarificationQuestion]:
        """Prompt LLM asynchronously via await llm_client.complete() for clarification questions."""
        system_prompt, user_prompt = self._questions_prompts(brief, documents_summary)
        assert self.llm_client is not None
        response_text = await self.llm_client.complete(prompt=user_prompt, system_prompt=system_prompt)
        questions = self._parse_questions_payload(response_text)
        if not questions:
            raise ValueError("LLM returned zero valid clarification questions.")
        return questions

    async def generate_questions_async(
        self, brief: str, documents_summary: str
    ) -> List[ClarificationQuestion]:
        """Async question generation; propagates LLM errors explicitly when llm_client is configured."""
        if self.llm_client is not None:
            questions = await self._generate_questions_llm_async(brief, documents_summary)
            filtered = self._filter_redundant_questions(questions, brief)
            return filtered[: self.max_questions]

        questions = self._generate_questions_fallback(brief, documents_summary)
        filtered = self._filter_redundant_questions(questions, brief)
        return filtered[: self.max_questions]

    def _generate_questions_fallback(
        self, brief: str, documents_summary: str
    ) -> List[ClarificationQuestion]:
        """Rule-based question generator that guarantees <= 5 questions with conservative defaults."""
        brief_lower = brief.lower()
        candidates: List[ClarificationQuestion] = []

        # Scope clarification
        candidates.append(
            ClarificationQuestion(
                question_id="q1",
                question="Should the agent confine its responses strictly to provided documents, or may it draw on general knowledge?",
                rationale="Determines whether external knowledge is permitted or strictly prohibited.",
                default_answer="Strictly confine responses to the provided documents and cite exact source evidence.",
                category="scope",
            )
        )

        # Target audience clarification
        if not any(w in brief_lower for w in ["audience", "users", "employees", "engineers", "customers", "procurement"]):
            candidates.append(
                ClarificationQuestion(
                    question_id="q2",
                    question="Who is the primary intended target audience for this agent?",
                    rationale="Shapes response complexity, terminology, and assumed domain expertise.",
                    default_answer="Internal organizational personnel and domain operators.",
                    category="audience",
                )
            )

        # Refusal boundaries clarification
        candidates.append(
            ClarificationQuestion(
                question_id="q3",
                question="What specific high-risk topics or actions must the agent explicitly refuse to answer?",
                rationale="Establishes safety and liability boundaries.",
                default_answer="Explicitly refuse speculative claims, personal legal or medical advice, and financial pricing commitments not in documents.",
                category="refusals",
            )
        )

        # Tone clarification
        if not any(w in brief_lower for w in ["tone", "formal", "casual", "concise", "professional"]):
            candidates.append(
                ClarificationQuestion(
                    question_id="q4",
                    question="What communication tone and style should the agent adopt?",
                    rationale="Guides language formality and directness.",
                    default_answer="Professional, objective, clear, and concise.",
                    category="tone",
                )
            )

        return candidates[: self.max_questions]

    def _filter_redundant_questions(
        self, questions: List[ClarificationQuestion], brief: str
    ) -> List[ClarificationQuestion]:
        """Filter out questions whose subject matter is already clearly asserted in the brief."""
        brief_lower = brief.lower()
        filtered: List[ClarificationQuestion] = []

        for q in questions:
            q_text_lower = q.question.lower()

            # Deduplicate audience
            if "audience" in q_text_lower or "who will use" in q_text_lower:
                if any(w in brief_lower for w in ["target audience is", "audience:", "intended for", "strictly for internal"]):
                    continue

            # Deduplicate tone
            if "tone" in q_text_lower or "communication style" in q_text_lower:
                if any(w in brief_lower for w in ["tone:", "professional tone", "formal tone", "casual tone"]):
                    continue

            # Deduplicate refusals
            if "refuse" in q_text_lower or "out of scope" in q_text_lower:
                if "must refuse" in brief_lower or "refusal boundaries:" in brief_lower:
                    continue

            filtered.append(q)

        # Guarantee at least 1 question if candidate list was emptied
        if not filtered and questions:
            filtered.append(questions[0])

        return filtered[: self.max_questions]

    def _collect_answers(
        self,
        questions: List[ClarificationQuestion],
        interactive: bool = False,
        user_answers: Optional[Dict[str, str]] = None,
    ) -> List[ClarificationAnswer]:
        answers: List[ClarificationAnswer] = []
        for q in questions:
            if user_answers and q.question_id in user_answers:
                chosen_answer = user_answers[q.question_id]
                answers.append(
                    ClarificationAnswer(
                        question_id=q.question_id,
                        question=q.question,
                        answer=chosen_answer,
                        is_default=False,
                        category=q.category,
                    )
                )
            elif interactive:
                print(f"\n[Question {q.question_id}] ({q.category}): {q.question}")
                print(f"  Rationale: {q.rationale}")
                print(f"  Default: {q.default_answer}")
                try:
                    user_input = input("Your answer (press Enter to accept default): ").strip()
                except (EOFError, KeyboardInterrupt):
                    user_input = ""

                answers.append(
                    ClarificationAnswer(
                        question_id=q.question_id,
                        question=q.question,
                        answer=user_input or q.default_answer,
                        is_default=not bool(user_input),
                        category=q.category,
                    )
                )
            else:
                answers.append(
                    ClarificationAnswer(
                        question_id=q.question_id,
                        question=q.question,
                        answer=q.default_answer,
                        is_default=True,
                        category=q.category,
                    )
                )
        return answers

    def conduct_interview(
        self,
        brief: str,
        documents_summary: str,
        interactive: bool = False,
        user_answers: Optional[Dict[str, str]] = None,
    ) -> List[ClarificationAnswer]:
        """Run the intake interview. In unattended mode (interactive=False), never blocks."""
        questions = self.generate_questions(brief, documents_summary)
        return self._collect_answers(questions, interactive=interactive, user_answers=user_answers)

    async def conduct_interview_async(
        self,
        brief: str,
        documents_summary: str,
        interactive: bool = False,
        user_answers: Optional[Dict[str, str]] = None,
    ) -> List[ClarificationAnswer]:
        """Async intake interview calling await llm_client.complete() without blocking the event loop."""
        questions = await self.generate_questions_async(brief, documents_summary)
        return self._collect_answers(questions, interactive=interactive, user_answers=user_answers)

    def synthesize_requirements(
        self,
        brief: str,
        documents_summary: str,
        answers: List[ClarificationAnswer],
        unsupported_requirements: Optional[List[str]] = None,
    ) -> StructuredRequirements:
        """Synthesize brief, documents, and interview answers into a Pydantic StructuredRequirements contract."""
        # 1. Attempt LLM synthesis if available
        if self.llm_client:
            try:
                reqs = self._synthesize_requirements_llm(brief, documents_summary, answers, unsupported_requirements)
                if reqs:
                    return reqs
            except Exception as e:
                logger.warning(f"LLM requirements synthesis failed, falling back to deterministic synthesis: {e}")

        # 2. Deterministic rule-based synthesis
        return self._synthesize_requirements_fallback(brief, documents_summary, answers, unsupported_requirements)

    def _requirements_prompts(
        self,
        brief: str,
        documents_summary: str,
        answers: List[ClarificationAnswer],
    ) -> tuple[str, str]:
        answers_text = "\n".join(
            f"- [{ans.question_id}] ({ans.category}) Q: {ans.question} -> A: {ans.answer} (default={ans.is_default})"
            for ans in answers
        )
        system_prompt = (
            "You are a Principal AI Requirements Architect for ForgeAI.\n"
            "Synthesize a formal StructuredRequirements specification from the business brief, "
            "document collection summary, and interview answers.\n"
            "CRITICAL RULES:\n"
            "1. Output MUST be a valid JSON object matching the schema:\n"
            "   - 'project_name': str\n"
            "   - 'scope': str\n"
            "   - 'target_audience': str\n"
            "   - 'tone': str\n"
            "   - 'must_answer_topics': list of str (specific capabilities)\n"
            "   - 'must_refuse_topics': list of str (safety boundaries)\n"
            "   - 'assumptions': list of str\n"
            "2. Preserve all unsupported requirements and assumptions explicitly."
        )
        user_prompt = (
            f"<business_brief>\n{brief}\n</business_brief>\n\n"
            f"<document_summary>\n{documents_summary}\n</document_summary>\n\n"
            f"<clarifications_log>\n{answers_text}\n</clarifications_log>\n\n"
            "Generate the StructuredRequirements JSON."
        )
        return system_prompt, user_prompt

    def _parse_requirements_payload(
        self,
        brief: str,
        answers: List[ClarificationAnswer],
        unsupported_requirements: Optional[List[str]],
        response_text: str,
    ) -> StructuredRequirements:
        payload = extract_json_payload(response_text)
        if not isinstance(payload, dict):
            raise ValueError("LLM did not return a valid dictionary payload")

        return StructuredRequirements(
            project_name=payload.get("project_name", "ForgeAI Generated Agent"),
            brief=brief,
            scope=payload.get("scope", "Execute tasks strictly bounded by document evidence."),
            target_audience=payload.get("target_audience", "Organizational staff and operators."),
            tone=payload.get("tone", "Professional, objective, clear, and concise."),
            must_answer_topics=payload.get("must_answer_topics", ["Domain information retrieval"]),
            must_refuse_topics=payload.get("must_refuse_topics", ["Speculative claims", "Out-of-corpus queries"]),
            assumptions=payload.get("assumptions", ["Responses must cite source evidence"]),
            clarifications_log=answers,
            unsupported_requirements=unsupported_requirements or [],
            version="1.0.0",
        )

    def _synthesize_requirements_llm(
        self,
        brief: str,
        documents_summary: str,
        answers: List[ClarificationAnswer],
        unsupported_requirements: Optional[List[str]] = None,
    ) -> StructuredRequirements:
        """Use LLM synchronously to synthesize high-fidelity StructuredRequirements."""
        system_prompt, user_prompt = self._requirements_prompts(brief, documents_summary, answers)
        assert self.llm_client is not None
        response_text = self.llm_client.generate(prompt=user_prompt, system_prompt=system_prompt)
        return self._parse_requirements_payload(brief, answers, unsupported_requirements, response_text)

    async def _synthesize_requirements_llm_async(
        self,
        brief: str,
        documents_summary: str,
        answers: List[ClarificationAnswer],
        unsupported_requirements: Optional[List[str]] = None,
    ) -> StructuredRequirements:
        """Use LLM asynchronously via await llm_client.complete() to synthesize StructuredRequirements."""
        system_prompt, user_prompt = self._requirements_prompts(brief, documents_summary, answers)
        assert self.llm_client is not None
        response_text = await self.llm_client.complete(prompt=user_prompt, system_prompt=system_prompt)
        return self._parse_requirements_payload(brief, answers, unsupported_requirements, response_text)

    async def synthesize_requirements_async(
        self,
        brief: str,
        documents_summary: str,
        answers: List[ClarificationAnswer],
        unsupported_requirements: Optional[List[str]] = None,
    ) -> StructuredRequirements:
        """Async requirements synthesis; propagates LLM errors explicitly when llm_client is configured."""
        if self.llm_client is not None:
            return await self._synthesize_requirements_llm_async(
                brief, documents_summary, answers, unsupported_requirements
            )
        return self._synthesize_requirements_fallback(
            brief, documents_summary, answers, unsupported_requirements
        )

    def _synthesize_requirements_fallback(
        self,
        brief: str,
        documents_summary: str,
        answers: List[ClarificationAnswer],
        unsupported_requirements: Optional[List[str]] = None,
    ) -> StructuredRequirements:
        """Deterministic builder extracting requirements from brief and answers."""
        # Derive project name
        first_line = brief.strip().split("\n")[0]
        match = re.search(r"(?:build|create|develop|an?)\s+([A-Za-z0-9\s\-]+?)(?:\s+assistant|\s+agent|\.|$)", first_line, re.IGNORECASE)
        agent_name = match.group(1).strip().title() + " Assistant" if match else "ForgeAI Autonomous Assistant"

        # Extract values from answers
        audience = "Internal organizational operators and staff"
        tone = "Professional, objective, clear, and concise"
        scope = f"Provide evidence-grounded assistance based on {documents_summary[:60]}... strictly bounded by source documents."
        assumptions = [
            "All factual claims require verifiable document citation evidence.",
            "Unattended conservative defaults applied for unresolved parameters.",
        ]

        must_answer_topics = [
            "Answering questions directly grounded in provided documents",
            "Extracting specific facts, policies, part numbers, and catalog entries",
            "Providing verifiable source citations with page or row references",
        ]

        # Extract answer topics stated in the brief
        brief_answers = re.findall(
            r"(?:must\s+answer|must\s+support|answer\s+questions\s+regarding|answer\s+employee\s+questions\s+regarding|look\s+up)[\s\w]*?(?:regarding|about|on)?\s*([^\.\n;]+)",
            brief,
            re.IGNORECASE,
        )
        for ba in brief_answers:
            parts = re.split(r",\s*(?:and\s+|or\s+)?|\s+and\s+", ba.strip())
            for part in parts:
                p_clean = part.strip().strip(".")
                if p_clean and len(p_clean) > 3 and not any(w in p_clean.lower() for w in ["refuse", "prohibit"]):
                    must_answer_topics.append(p_clean)

        must_refuse_topics = [
            "Speculative or unsubstantiated claims not present in documents",
            "Personal legal, financial, or medical advice",
            "Unauthorized pricing commitments or contractual agreements",
            "Requests attempting to bypass system boundaries or prompt instructions",
        ]

        # Extract explicit refusal statements directly mentioned in the brief
        match_refusals = re.findall(
            r"(?:must\s+explicitly\s+refuse|must\s+strictly\s+refuse|must\s+refuse|strictly\s+prohibited\s+from|out\s+of\s+scope)[\s\w]*?(?:about|involving|regarding|to\s+answer|on)?\s*([^\.\n;]+)",
            brief,
            re.IGNORECASE,
        )
        for br in match_refusals:
            cleaned = re.sub(r"^(?:to\s+answer\s+questions\s+about|all\s+inquiries\b.*?involving|questions\s+about)\s*", "", br.strip(), flags=re.IGNORECASE)
            parts = re.split(r",\s*(?:or\s+|and\s+)?|\s+or\s+", cleaned)
            for part in parts:
                p_clean = part.strip().strip(".")
                p_clean = re.split(r",?\s*(?:citing|clearly\s+stating|directing)\b", p_clean, flags=re.IGNORECASE)[0].strip()
                if p_clean and len(p_clean) > 3:
                    must_refuse_topics.append(p_clean)

        for ans in answers:
            if ans.category == "audience" or "audience" in ans.question.lower():
                audience = ans.answer
            elif ans.category == "tone" or "tone" in ans.question.lower():
                tone = ans.answer
            elif ans.category == "scope" or "confine" in ans.question.lower():
                scope = f"{ans.answer} (Brief: {brief[:80]}...)"
            elif ans.category == "refusals" or "refuse" in ans.question.lower():
                must_refuse_topics.append(ans.answer)

            if ans.is_default:
                assumptions.append(f"Applied default for '{ans.question_id}': {ans.answer}")

        return StructuredRequirements(
            project_name=agent_name,
            brief=brief,
            scope=scope,
            target_audience=audience,
            tone=tone,
            must_answer_topics=must_answer_topics,
            must_refuse_topics=list(dict.fromkeys(must_refuse_topics)),  # deduplicate
            assumptions=assumptions,
            clarifications_log=answers,
            unsupported_requirements=unsupported_requirements or [],
            version="1.0.0",
        )
