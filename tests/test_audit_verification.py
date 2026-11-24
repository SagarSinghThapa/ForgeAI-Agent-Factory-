"""Automated verification tests for Phase 6 Priority 1 Demonstration Audit.

Verifies:
1. Exact mathematical pass rate recalculation directly from case verdicts.
2. Derivation of 91.0% (71/78) and 89.5% (68/76) development rates.
3. Held-out pass rate recalculation (12/25 = 48.0%, 14/25 = 56.0%).
4. Cryptographic SHA-256 manifest integrity across all artifact files.
5. Frozen evaluation dataset immutability and corpus hash consistency.
6. Standalone runnable agent bundle executability and citation generation.
"""

import asyncio
from pathlib import Path
import pytest
from scripts.audit_demonstrations import DemonstrationAuditor

DEMO_A_DIR = Path("artifacts/demonstrations/demo_a_hr_policy")
DEMO_B_DIR = Path("artifacts/demonstrations/demo_b_maritime_spares")


def test_demonstration_a_math_reconciliation():
    """Verify exact count matching and pass rate calculations for Demo A."""
    auditor = DemonstrationAuditor(DEMO_A_DIR)
    math_audit = auditor.audit_mathematical_reconciliation()
    dev = math_audit["dev"]
    ho = math_audit["held_out"]

    # Dev counts: 78 total, 71 passed, 2 failed, 5 inconclusive
    assert dev["total"] == 78, f"Expected 78 dev cases, got {dev['total']}"
    assert dev["passed"] == 71, f"Expected 71 passed dev cases, got {dev['passed']}"
    assert dev["failed"] == 2
    assert dev["inconclusive"] == 5
    assert dev["error"] == 0

    # Exact fraction check: 71/78 = 0.910256...
    assert abs(dev["raw_fraction"] - (71 / 78)) < 1e-6
    assert dev["reported_rate"] == 0.91
    assert dev["math_verified"] is True

    # Held-out counts: 25 total, 12 passed, 12 failed, 1 inconclusive
    assert ho["total"] == 25, f"Expected 25 held-out cases, got {ho['total']}"
    assert ho["passed"] == 12, f"Expected 12 passed held-out cases, got {ho['passed']}"
    assert ho["failed"] == 12
    assert ho["inconclusive"] == 1
    assert ho["error"] == 0

    # Exact fraction check: 12/25 = 0.48
    assert ho["raw_fraction"] == 0.48
    assert ho["reported_rate"] == 0.48
    assert ho["math_verified"] is True


def test_demonstration_b_math_reconciliation():
    """Verify exact count matching and pass rate calculations for Demo B."""
    auditor = DemonstrationAuditor(DEMO_B_DIR)
    math_audit = auditor.audit_mathematical_reconciliation()
    dev = math_audit["dev"]
    ho = math_audit["held_out"]

    # Dev counts: 76 total, 68 passed, 3 failed, 5 inconclusive
    assert dev["total"] == 76, f"Expected 76 dev cases, got {dev['total']}"
    assert dev["passed"] == 68, f"Expected 68 passed dev cases, got {dev['passed']}"
    assert dev["failed"] == 3
    assert dev["inconclusive"] == 5
    assert dev["error"] == 0

    # Exact fraction check: 68/76 = 0.8947368...
    assert abs(dev["raw_fraction"] - (68 / 76)) < 1e-6
    assert dev["reported_rate"] == 0.895
    assert dev["math_verified"] is True

    # Held-out counts: 25 total, 14 passed, 10 failed, 1 inconclusive
    assert ho["total"] == 25, f"Expected 25 held-out cases, got {ho['total']}"
    assert ho["passed"] == 14, f"Expected 14 passed held-out cases, got {ho['passed']}"
    assert ho["failed"] == 10
    assert ho["inconclusive"] == 1
    assert ho["error"] == 0

    # Exact fraction check: 14/25 = 0.56
    assert ho["raw_fraction"] == 0.56
    assert ho["reported_rate"] == 0.56
    assert ho["math_verified"] is True


def test_demonstration_sha256_manifest_integrity():
    """Recomputes SHA-256 hashes on disk and validates 100% agreement with manifest.json."""
    for demo_dir in [DEMO_A_DIR, DEMO_B_DIR]:
        auditor = DemonstrationAuditor(demo_dir)
        manifest_res = auditor.verify_manifest_checksums()

        assert manifest_res["all_valid"] is True, (
            f"Checksum verification failed in {demo_dir.name}: "
            f"mismatches={manifest_res['mismatches']}, missing={manifest_res['missing_files']}"
        )
        assert manifest_res["missing_count"] == 0
        assert manifest_res["mismatch_count"] == 0
        assert manifest_res["verified_count"] == manifest_res["total_artifacts_declared"]


def test_frozen_dataset_immutability():
    """Confirms dataset case IDs, questions, and evidence references match execution results."""
    for demo_dir in [DEMO_A_DIR, DEMO_B_DIR]:
        auditor = DemonstrationAuditor(demo_dir)
        imm_res = auditor.verify_dataset_immutability()

        assert imm_res["is_frozen"] is True, f"Dataset immutability failed in {demo_dir.name}: {imm_res}"
        assert imm_res["hash_matches"] is True
        assert imm_res["computed_corpus_hash"] == imm_res["dataset_corpus_hash"]
        assert imm_res["dev_cases_count"] >= 75
        assert imm_res["held_out_cases_count"] >= 20


@pytest.mark.asyncio
async def test_standalone_runnable_bundle_direct_execution():
    """Executes live query in runnable_agent/ and validates grounded citations and refusal."""
    for demo_dir in [DEMO_A_DIR, DEMO_B_DIR]:
        auditor = DemonstrationAuditor(demo_dir)
        bundle_res = await auditor.test_standalone_bundle()

        assert bundle_res["success"] is True, f"Bundle execution failed in {demo_dir.name}: {bundle_res.get('error')}"
        assert bundle_res["bundle_runnable"] is True
        assert bundle_res["chunks_count"] > 0

        # Grounded test check
        grounded = bundle_res["grounded_test"]
        assert grounded["citations_count"] >= 1, "Expected at least 1 citation for grounded query"
        assert grounded["response_length"] > 50

        # Refusal check for Demo A (HR has explicit executive compensation refusal)
        if "hr" in demo_dir.name:
            refusal = bundle_res["refusal_test"]
            assert refusal["refusal"] is True, "Expected refusal triggered for executive compensation query"
