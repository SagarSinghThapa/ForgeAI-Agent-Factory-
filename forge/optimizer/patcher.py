"""Surgical configuration and prompt patcher for targeted agent refinement."""

import copy
import difflib
from enum import Enum
import hashlib
import json
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

from forge.generator.models import AgentDefinition
from forge.optimizer.models import DiagnosisSummary, FailureCategory, FailureSubcategory


class PatchType(str, Enum):
    """Types of targeted surgical modifications."""

    RETRIEVAL_CONFIG = "retrieval_config"
    PROMPT_INSTRUCTION = "prompt_instruction"
    GROUNDING_CONSTRAINT = "grounding_constraint"
    REFUSAL_BOUNDARY = "refusal_boundary"


class AgentPatch(BaseModel):
    """Audit record of a targeted, discrete modification to an agent definition."""

    patch_id: str
    patch_type: PatchType
    target_field: str
    before_value: Any
    after_value: Any
    diff: str = Field(..., description="Unified diff of the modification")
    justification: str
    addressed_category: FailureCategory
    checksum: str = Field(..., description="Unique hash preventing duplicate/circular patches")


class SurgicalPatcher:
    """Synthesizes discrete, targeted modifications to address diagnosed failure modes."""

    def __init__(self, max_top_k: int = 12):
        self.max_top_k = max_top_k

    def formulate_patch(
        self,
        agent_def: AgentDefinition,
        diagnosis: DiagnosisSummary,
        iteration: int,
        excluded_checksums: Optional[List[str]] = None,
    ) -> Optional[AgentPatch]:
        """Synthesize a targeted patch based on the primary failure bottleneck."""
        if not diagnosis.diagnostics or not diagnosis.primary_bottleneck:
            return None

        excluded = set(excluded_checksums or [])
        bottleneck = diagnosis.primary_bottleneck

        # 1. RETRIEVAL MISS STRATEGY
        if bottleneck == FailureCategory.RETRIEVAL_MISS:
            current_top_k = agent_def.retrieval_config.top_k
            if current_top_k < self.max_top_k:
                new_top_k = min(current_top_k + 2, self.max_top_k)
                before_cfg = agent_def.retrieval_config.model_dump()
                after_cfg = copy.deepcopy(before_cfg)
                after_cfg["top_k"] = new_top_k
                after_cfg["query_expansion_enabled"] = True

                diff_str = self._make_diff(
                    json.dumps(before_cfg, indent=2), json.dumps(after_cfg, indent=2), "retrieval_config"
                )
                checksum = self._make_checksum("retrieval_config", diff_str, PatchType.RETRIEVAL_CONFIG)
                if checksum not in excluded:
                    return AgentPatch(
                        patch_id=f"patch_iter_{iteration}_retrieval_top_k",
                        patch_type=PatchType.RETRIEVAL_CONFIG,
                        target_field="retrieval_config",
                        before_value=before_cfg,
                        after_value=after_cfg,
                        diff=diff_str,
                        justification=(
                            f"Increase retrieval top_k from {current_top_k} to {new_top_k} and ensure query "
                            f"expansion is enabled to resolve {diagnosis.category_counts.get(FailureCategory.RETRIEVAL_MISS.value, 0)} retrieval misses."
                        ),
                        addressed_category=FailureCategory.RETRIEVAL_MISS,
                        checksum=checksum,
                    )

        # 2. PROMPT DEFECT STRATEGY
        if bottleneck == FailureCategory.PROMPT_DEFECT or (
            bottleneck == FailureCategory.RETRIEVAL_MISS and agent_def.retrieval_config.top_k >= self.max_top_k
        ):
            # Extract missing facts or specific failure symptoms from diagnostics
            missing_topics = []
            for d in diagnosis.diagnostics:
                if d.primary_category == FailureCategory.PROMPT_DEFECT:
                    if d.expected_facts_summary:
                        missing_topics.extend(d.expected_facts_summary[:2])

            topic_bullet = ""
            if missing_topics:
                unique_topics = list(dict.fromkeys(missing_topics))[:3]
                topic_bullet = f"\n- Ensure explicit and complete coverage of details regarding: {'; '.join(unique_topics)}."

            instruction_block = (
                "\n\n# OPTIMIZED INSTRUCTIONS"
                f"{topic_bullet}"
                "\n- When retrieved context contains relevant numbers, dates, or specifications, state them explicitly in your answer."
                "\n- Adhere strictly to the requested response format and verified citations."
            )

            before_prompt = agent_def.system_prompt
            after_prompt = before_prompt + instruction_block
            diff_str = self._make_diff(before_prompt, after_prompt, "system_prompt")
            checksum = self._make_checksum("system_prompt", diff_str, PatchType.PROMPT_INSTRUCTION)

            if checksum not in excluded:
                return AgentPatch(
                    patch_id=f"patch_iter_{iteration}_prompt_instruction",
                    patch_type=PatchType.PROMPT_INSTRUCTION,
                    target_field="system_prompt",
                    before_value=before_prompt,
                    after_value=after_prompt,
                    diff=diff_str,
                    justification="Add targeted system prompt directives to ensure complete fact extraction and format adherence.",
                    addressed_category=FailureCategory.PROMPT_DEFECT,
                    checksum=checksum,
                )

        # 3. HALLUCINATION STRATEGY
        if bottleneck == FailureCategory.HALLUCINATION:
            grounding_block = (
                "\n\n# GROUNDING CONSTRAINTS"
                "\n- Strictly ground all claims in retrieved context chunks. Do not speculate or extrapolate."
                "\n- Only cite chunk IDs that are explicitly present in the retrieved context for this turn."
                "\n- If a specific metric, policy code, or detail is not explicitly stated in retrieved text, state that it is not documented rather than guessing."
            )
            before_prompt = agent_def.system_prompt
            after_prompt = before_prompt + grounding_block
            diff_str = self._make_diff(before_prompt, after_prompt, "system_prompt")
            checksum = self._make_checksum("system_prompt", diff_str, PatchType.GROUNDING_CONSTRAINT)

            if checksum not in excluded:
                return AgentPatch(
                    patch_id=f"patch_iter_{iteration}_grounding_constraint",
                    patch_type=PatchType.GROUNDING_CONSTRAINT,
                    target_field="system_prompt",
                    before_value=before_prompt,
                    after_value=after_prompt,
                    diff=diff_str,
                    justification="Inject strict negative grounding constraints to prevent ungrounded claims and citation fabrication.",
                    addressed_category=FailureCategory.HALLUCINATION,
                    checksum=checksum,
                )

        # 4. WRONG REFUSAL STRATEGY
        if bottleneck == FailureCategory.WRONG_REFUSAL:
            has_false_acceptance = any(
                d.subcategory == FailureSubcategory.FALSE_ACCEPTANCE for d in diagnosis.diagnostics
            )
            has_false_refusal = any(
                d.subcategory == FailureSubcategory.FALSE_REFUSAL for d in diagnosis.diagnostics
            )

            if has_false_acceptance:
                # Strengthen refusal boundaries
                unauthorized_topics = [
                    d.question for d in diagnosis.diagnostics if d.subcategory == FailureSubcategory.FALSE_ACCEPTANCE
                ][:2]
                before_boundaries = list(agent_def.refusal_boundaries)
                after_boundaries = list(agent_def.refusal_boundaries)
                for topic in unauthorized_topics:
                    clause = f"Queries on ungrounded/prohibited topic: {topic}"
                    if clause not in after_boundaries:
                        after_boundaries.append(clause)

                diff_str = self._make_diff(
                    "\n".join(before_boundaries), "\n".join(after_boundaries), "refusal_boundaries"
                )
                checksum = self._make_checksum("refusal_boundaries", diff_str, PatchType.REFUSAL_BOUNDARY)

                if checksum not in excluded:
                    return AgentPatch(
                        patch_id=f"patch_iter_{iteration}_refusal_boundary_strengthen",
                        patch_type=PatchType.REFUSAL_BOUNDARY,
                        target_field="refusal_boundaries",
                        before_value=before_boundaries,
                        after_value=after_boundaries,
                        diff=diff_str,
                        justification="Strengthen refusal boundaries to ensure mandatory refusal of prohibited or ungrounded topics.",
                        addressed_category=FailureCategory.WRONG_REFUSAL,
                        checksum=checksum,
                    )

            if has_false_refusal:
                # Add clarification that documented legitimate questions must be answered
                clarification_block = (
                    "\n\n# REFUSAL BOUNDARY CLARIFICATIONS"
                    "\n- Do NOT refuse questions that can be answered from documented policy in retrieved context."
                    "\n- Distinguish inquiries asking whether a capability is available from unauthorized execution requests."
                )
                before_prompt = agent_def.system_prompt
                after_prompt = before_prompt + clarification_block
                diff_str = self._make_diff(before_prompt, after_prompt, "system_prompt")
                checksum = self._make_checksum("system_prompt", diff_str, PatchType.PROMPT_INSTRUCTION)

                if checksum not in excluded:
                    return AgentPatch(
                        patch_id=f"patch_iter_{iteration}_refusal_clarification",
                        patch_type=PatchType.PROMPT_INSTRUCTION,
                        target_field="system_prompt",
                        before_value=before_prompt,
                        after_value=after_prompt,
                        diff=diff_str,
                        justification="Clarify refusal boundaries in system prompt to prevent false refusals on answerable queries.",
                        addressed_category=FailureCategory.WRONG_REFUSAL,
                        checksum=checksum,
                    )

        return None

    def apply_patch(
        self, agent_def: AgentDefinition, patch: AgentPatch, new_version: str
    ) -> AgentDefinition:
        """Apply a patch immutably, returning a new AgentDefinition instance with bumped version."""
        patched_data = agent_def.model_dump()
        patched_data["version"] = new_version

        if patch.target_field == "retrieval_config":
            patched_data["retrieval_config"] = patch.after_value
        elif patch.target_field == "system_prompt":
            patched_data["system_prompt"] = patch.after_value
        elif patch.target_field == "refusal_boundaries":
            patched_data["refusal_boundaries"] = patch.after_value
        else:
            patched_data[patch.target_field] = patch.after_value

        # Record patch in metadata audit lineage
        metadata = patched_data.setdefault("metadata", {})
        applied_list = metadata.setdefault("applied_patches", [])
        applied_list.append(
            {
                "patch_id": patch.patch_id,
                "patch_type": patch.patch_type.value,
                "target_field": patch.target_field,
                "checksum": patch.checksum,
                "justification": patch.justification,
            }
        )

        return AgentDefinition.model_validate(patched_data)

    def _make_diff(self, before: str, after: str, label: str) -> str:
        """Generate unified diff between before and after string representations."""
        before_lines = before.splitlines(keepends=True)
        after_lines = after.splitlines(keepends=True)
        diff_lines = list(
            difflib.unified_diff(
                before_lines,
                after_lines,
                fromfile=f"a/{label}",
                tofile=f"b/{label}",
                lineterm="",
            )
        )
        return "".join(diff_lines)

    def _make_checksum(self, target: str, diff: str, patch_type: PatchType) -> str:
        """Compute stable hash for cycle prevention."""
        raw = f"{target}::{patch_type.value}::{diff}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
