"""Automated unit tests for Intake Interviewer and Structured Requirements contract."""

import json
from unittest.mock import MagicMock
import pytest

from forge.core.llm.base import BaseLLMClient
from forge.intake.interviewer import IntakeInterviewer
from forge.intake.models import StructuredRequirements, ClarificationAnswer


def test_question_limit_strict_ceiling():
    """Verify that generated questions never exceed 5 questions across multiple briefs."""
    briefs = [
        "Build an HR assistant for Singapore office employees covering leaves and insurance.",
        "Create a procurement assistant for vessel chief engineers to check spare part stock.",
        "Build an intelligent query system for enterprise logistics documentation.",
        "A system that reads policies and answers questions from staff.",
    ]

    interviewer = IntakeInterviewer()
    for b in briefs:
        questions = interviewer.generate_questions(brief=b, documents_summary="Collection of 5 policy documents")
        assert len(questions) <= 5
        assert len(questions) >= 1
        for q in questions:
            assert q.question_id is not None
            assert q.default_answer is not None
            assert len(q.default_answer.strip()) > 0


def test_brief_deduplication():
    """Verify that facts explicitly asserted in the brief are not asked as questions."""
    # Brief explicitly states target audience and tone
    brief = (
        "Build a Maritime procurement assistant intended for vessel chief engineers. "
        "Communication tone: formal and concise. "
        "Must refuse any pricing negotiation requests."
    )

    interviewer = IntakeInterviewer()
    questions = interviewer.generate_questions(brief=brief, documents_summary="Spare parts inventory CSV")

    # None of the generated questions should ask who the audience is or what tone to use
    for q in questions:
        q_lower = q.question.lower()
        assert "target audience" not in q_lower
        assert "communication tone" not in q_lower


def test_unattended_mode_never_blocks():
    """Verify that unattended mode runs completely headless and logs default answers."""
    interviewer = IntakeInterviewer()
    brief = "Build an HR assistant for leave policies."

    answers = interviewer.conduct_interview(
        brief=brief,
        documents_summary="HR leave PDF handbook",
        interactive=False,
    )

    assert len(answers) <= 5
    assert len(answers) >= 1
    for ans in answers:
        assert ans.is_default is True
        assert ans.answer is not None


def test_custom_user_answers():
    """Verify that providing explicit user answers overrides defaults."""
    interviewer = IntakeInterviewer()
    brief = "Build an assistant for vessel inventory."

    custom_answers = {
        "q1": "Only answer questions regarding marine propulsion components.",
        "q2": "Authorized ship superintendents only.",
    }

    answers = interviewer.conduct_interview(
        brief=brief,
        documents_summary="Parts CSV",
        interactive=False,
        user_answers=custom_answers,
    )

    q1_ans = next(a for a in answers if a.question_id == "q1")
    assert q1_ans.answer == "Only answer questions regarding marine propulsion components."
    assert q1_ans.is_default is False


def test_synthesize_requirements_preserves_unsupported_and_assumptions():
    """Verify requirements synthesis preserves assumptions and unsupported requirements."""
    interviewer = IntakeInterviewer()
    brief = "Create an HR benefits assistant."
    answers = [
        ClarificationAnswer(
            question_id="q1",
            question="Scope boundary?",
            answer="Strictly Singapore office benefits.",
            is_default=False,
            category="scope",
        ),
        ClarificationAnswer(
            question_id="q2",
            question="Tone?",
            answer="Empathetic, clear, and professional.",
            is_default=True,
            category="tone",
        ),
    ]
    unsupported = [
        "Real-time payroll tax computation (no tax tables provided in corpus)",
        "Direct SAP ERP writeback (no ERP integration provided)",
    ]

    reqs = interviewer.synthesize_requirements(
        brief=brief,
        documents_summary="HR policy docs",
        answers=answers,
        unsupported_requirements=unsupported,
    )

    assert isinstance(reqs, StructuredRequirements)
    assert reqs.target_audience is not None
    assert reqs.tone == "Empathetic, clear, and professional."
    assert len(reqs.must_answer_topics) >= 1
    assert len(reqs.must_refuse_topics) >= 1
    # Check unsupported requirements are preserved
    assert len(reqs.unsupported_requirements) == 2
    assert "Real-time payroll tax computation" in reqs.unsupported_requirements[0]
    # Check assumptions are tracked
    assert any("Applied default for 'q2'" in a for a in reqs.assumptions)


def test_intake_with_mock_llm():
    """Verify that LLM-driven question generation and synthesis parse structured outputs properly."""
    mock_llm = MagicMock(spec=BaseLLMClient)

    # Mock response for questions
    mock_llm.generate.side_effect = [
        json.dumps([
            {
                "question_id": "q1",
                "question": "What is the primary document language?",
                "rationale": "Clarifies multi-lingual needs.",
                "default_answer": "English.",
                "category": "operational",
            },
            {
                "question_id": "q2",
                "question": "Should currency values be converted to USD?",
                "rationale": "Clarifies currency handling.",
                "default_answer": "Preserve original document currency without conversion.",
                "category": "operational",
            },
        ]),
        json.dumps({
            "project_name": "Marine Spares Procurement Assistant",
            "scope": "Verify part availability and specifications from supplier catalogs.",
            "target_audience": "Chief engineers and procurement officers.",
            "tone": "Technical, concise, and accurate.",
            "must_answer_topics": ["Stock status", "Cross-reference part numbers"],
            "must_refuse_topics": ["Price haggling", "Non-catalog part procurement"],
            "assumptions": ["Catalog is updated weekly"],
        }),
    ]

    interviewer = IntakeInterviewer(llm_client=mock_llm)
    questions = interviewer.generate_questions("Brief", "Summary")
    assert len(questions) == 2
    assert questions[0].question_id == "q1"

    reqs = interviewer.synthesize_requirements("Brief", "Summary", [])
    assert reqs.project_name == "Marine Spares Procurement Assistant"
    assert reqs.target_audience == "Chief engineers and procurement officers."
    assert "Stock status" in reqs.must_answer_topics


@pytest.mark.asyncio
async def test_intake_async_uses_complete_and_propagates_errors():
    """Verify async intake calls await llm_client.complete() and propagates provider errors explicitly."""
    from unittest.mock import AsyncMock
    from forge.core.llm.base import ProviderTimeoutError

    mock_llm = MagicMock(spec=BaseLLMClient)
    mock_llm.complete = AsyncMock(
        side_effect=[
            json.dumps([
                {
                    "question_id": "q1",
                    "question": "Which academic year rules apply?",
                    "rationale": "Scope clarity.",
                    "default_answer": "Current academic year 2026.",
                    "category": "scope",
                }
            ]),
            json.dumps({
                "project_name": "Campus Placement Assistant",
                "scope": "Answer internship and placement policy questions.",
                "target_audience": "University students",
                "tone": "Clear and factual",
                "must_answer_topics": ["Internship eligibility"],
                "must_refuse_topics": ["Salary guarantees"],
                "assumptions": ["Cite official policy"],
            }),
        ]
    )

    interviewer = IntakeInterviewer(llm_client=mock_llm)
    answers = await interviewer.conduct_interview_async("Build placement assistant.", "3 docs", interactive=False)
    reqs = await interviewer.synthesize_requirements_async("Build placement assistant.", "3 docs", answers)

    assert len(answers) == 1
    assert reqs.project_name == "Campus Placement Assistant"
    assert mock_llm.complete.await_count == 2
    assert mock_llm.generate.call_count == 0

    failing_llm = MagicMock(spec=BaseLLMClient)
    failing_llm.complete = AsyncMock(side_effect=ProviderTimeoutError("Timed out"))
    failing_interviewer = IntakeInterviewer(llm_client=failing_llm)
    with pytest.raises(ProviderTimeoutError):
        await failing_interviewer.generate_questions_async("Brief", "Docs")
