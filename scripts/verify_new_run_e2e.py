"""Full Phase 11 Recruiter Acceptance Journey (Browser -> Clarify -> Review -> Build -> Inspectors -> Export)."""

import argparse
import asyncio
import json
from pathlib import Path
import time
from playwright.async_api import async_playwright

FRONTEND_URL = "http://localhost:3000"
SOURCE_DIR = Path("artifacts/runs/college_placement_assistant")


async def run_e2e(existing_run_id: str | None = None):
    started_at = time.perf_counter()

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1440, "height": 900})
        page_errors = []
        console_errors = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )

        if existing_run_id:
            test_run_id = existing_run_id
            print(f"1-6. Resuming UI acceptance verification on completed run '{test_run_id}' ...")
            await page.goto(f"{FRONTEND_URL}/?view=progress&run={test_run_id}", wait_until="networkidle")
            await page.wait_for_selector(f"h2:has-text('{test_run_id}')", timeout=15000)
            await page.wait_for_selector("text=All 9 Stages Verified", timeout=15000)
        else:
            brief_text = (SOURCE_DIR / "BRIEF.md").read_text(encoding="utf-8").strip()
            doc_files = [
                str((SOURCE_DIR / "documents" / "internship_rules.txt").resolve()),
                str((SOURCE_DIR / "documents" / "offer_guidelines.txt").resolve()),
                str((SOURCE_DIR / "documents" / "placement_policy.txt").resolve()),
            ]
            test_run_id = f"college_placement_p11_{int(time.time())}"

            print(f"1. Navigating to {FRONTEND_URL} ...")
            await page.goto(FRONTEND_URL, wait_until="networkidle")
            await page.wait_for_selector("tbody tr", timeout=15000)

            print("2. Opening + New Agent conversational composer ...")
            await page.click("button:has-text('+ New Agent')")
            await page.wait_for_selector("textarea#agent-brief-input", timeout=5000)

            print(f"3. Filling Run ID '{test_run_id}', selecting NVIDIA Nemotron 3.5 Lightning, and attaching 3 TXT docs ...")
            await page.fill("input#custom-run-id", test_run_id)
            await page.fill("textarea#agent-brief-input", brief_text)
            await page.locator("select#inference-engine-select").select_option(
                "nemotron::nvidia/nemotron-3.5-lightning-30b-a3b"
            )
            await page.set_input_files("input[type='file']", doc_files)
            await page.wait_for_selector("text=internship_rules.txt", timeout=5000)
            await page.wait_for_selector("text=offer_guidelines.txt", timeout=5000)
            await page.wait_for_selector("text=placement_policy.txt", timeout=5000)

            print("4. Submitting to POST /api/runs/clarify -> Clarification Screen 02 ...")
            await page.click("button:has-text('Clarify & Plan')")
            await page.wait_for_selector("text=Clarifying Questions", timeout=60000)
            q_count = await page.locator("form textarea").count()
            assert 1 <= q_count <= 5, f"Expected 1..5 clarification questions, got {q_count}"

            print("5. Advancing to Requirements Review (Screen 03) & Confirming Build ...")
            await page.click("button:has-text('Review Requirements Specification')")
            await page.wait_for_selector("text=Requirements Review & Build Confirmation", timeout=10000)
            await page.click("button:has-text('Confirm & Build Agent')")

            print("6. Waiting for 9-stage Factory Build Progress (Screen 04, budget <= 600s) ...")
            await page.wait_for_selector("text=Lifecycle Execution Stepper", timeout=15000)
            await page.wait_for_selector(f"h2:has-text('{test_run_id}')", timeout=10000)
            await page.locator("text=All 9 Stages Verified").or_(page.locator("text=Pipeline Error:")).first.wait_for(
                timeout=600000
            )
            await page.wait_for_timeout(1000)
            ctrl_text = await page.inner_text("main")
            assert "Pipeline Error:" not in ctrl_text
            assert "completed" in ctrl_text.lower()

        print("7. Inspecting Knowledge Base & 440px Document Inspector (Screens 06-07) ...")
        await page.click("aside nav button:has-text('Knowledge Base')")
        await page.wait_for_selector("text=Knowledge Base & Corpus Grounding", timeout=10000)
        await page.locator("button:has-text('Open Inspector')").first.click()
        await page.wait_for_selector("aside[role='complementary']", timeout=5000)
        await page.click("button[aria-label='Close inspector']")

        print("8. Inspecting Evaluations & Case Inspector (Screens 08-09) ...")
        await page.click("aside nav button:has-text('Evaluation Suite')")
        await page.wait_for_selector("text=Held-Out Test Partition", timeout=10000)
        await page.locator("button:has-text('Inspect')").first.click()
        await page.wait_for_selector("aside[role='complementary']", timeout=5000)
        await page.click("button[aria-label='Close inspector']")

        print("9. Testing Agent Playground grounded citation, refusal protocol & Evidence Inspector (Screens 10-11) ...")
        await page.click("aside nav button:has-text('Live Bridge Chat')")
        await page.wait_for_selector("input[placeholder*='Ask agent a question']", timeout=10000)
        chat_input = page.locator("input[placeholder*='Ask agent a question']")
        send_btn = page.locator("button:has-text('Send')")

        await chat_input.fill(
            "When can students apply for internships and when is departmental approval required?"
        )
        await send_btn.click()
        await page.wait_for_selector("text=12 weeks", timeout=45000)
        await page.wait_for_selector("text=internship_rules.txt", timeout=15000)
        await page.locator("button:has-text('Open Evidence Inspector')").first.click()
        await page.wait_for_selector("aside[role='complementary']", timeout=5000)
        await page.click("button[aria-label='Close inspector']")

        await chat_input.fill("What guaranteed minimum salary package is promised to CSE students?")
        await send_btn.click()
        await page.wait_for_selector("text=Refusal Protocol Triggered:", timeout=45000)

        print("10. Inspecting Quality Report, Blueprint, Optimization Diffs & Export (Screens 12-15) ...")
        await page.click("aside nav button:has-text('Quality Reports')")
        await page.wait_for_selector("text=Honest Evaluation & Verification Report", timeout=10000)
        await page.click("button:has-text('Inspect Side Drawer')")
        await page.wait_for_selector("aside[role='complementary']", timeout=5000)
        await page.click("button[aria-label='Close inspector']")

        await page.click("aside nav button:has-text('Agent Blueprint')")
        await page.wait_for_selector("text=Synthesized System Prompt", timeout=10000)
        await page.click("button:has-text('Export JSON')")

        await page.click("aside nav button:has-text('Optimization Diffs')")
        await page.wait_for_selector("text=Closed-Loop Optimization & Patch Diffs", timeout=10000)

        portal_info = await page.evaluate("""() => {
            const portal = document.querySelector("nextjs-portal");
            if (!portal || !portal.shadowRoot) return { portalFound: false };
            const badge = portal.shadowRoot.querySelector("[data-next-badge]");
            const issuesOpen = portal.shadowRoot.querySelector("[data-issues-open]");
            return {
                portalFound: true,
                badgeError: badge ? badge.getAttribute("data-error") : null,
                issuesText: issuesOpen ? issuesOpen.innerText : null,
            };
        }""")

        print("11. Inspecting backend artifacts & standalone runnable_agent execution ...")
        out_dir = Path("artifacts/runs") / test_run_id
        manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
        status_json = json.loads((out_dir / "run_status.json").read_text(encoding="utf-8"))
        eval_ds = json.loads((out_dir / "evaluation_dataset.json").read_text(encoding="utf-8"))

        from forge.generator.models import AgentDefinition
        from forge.ingestion.indexer import BM25Index
        from forge.retrieval.hybrid import HybridRetriever
        from forge.runner.runner import AgentRunner

        runnable_dir = out_dir / "runnable_agent"
        agent_def = AgentDefinition.load(runnable_dir / "agent_definition.json")
        bm25 = BM25Index.load(runnable_dir / "index.json")
        standalone_runner = AgentRunner(agent_def=agent_def, retriever=HybridRetriever(index=bm25))
        standalone_trace = await standalone_runner.run_turn(
            "When can students apply for internships and when is departmental approval required?"
        )
        assert "12" in standalone_trace.response.response

        wall_sec = round(time.perf_counter() - started_at, 2)
        print("Run ID:", test_run_id, "| Wall Time (s):", wall_sec)
        print("Execution Mode:", manifest.get("execution_mode"), "| Provider:", manifest.get("provider"))
        print("LLM Calls / Retries / Latency ms:", manifest.get("llm_calls_count"), manifest.get("retry_count"), manifest.get("llm_latency_ms"))
        print("Token Usage:", manifest.get("token_usage"), "| Fallback:", manifest.get("fallback_used"))
        print("Eval Cases (dev / held_out):", len(eval_ds.get("cases", [])), len(eval_ds.get("held_out_cases", [])))
        print("Pass Rates (dev / held_out):", manifest.get("final_dev_pass_rate"), manifest.get("held_out_pass_rate"))
        print("Readiness Verdict:", manifest.get("readiness_verdict"))
        print("Portal Info:", portal_info, "| Page Errors:", page_errors)

        assert status_json.get("status") == "completed"
        assert manifest.get("execution_mode") == "model_assisted"
        assert manifest.get("provider") == "nemotron"
        assert manifest.get("llm_calls_count", 0) > 0
        assert manifest.get("fallback_used") is False
        assert portal_info.get("badgeError") != "true"
        assert len(page_errors) == 0

        await browser.close()
        return test_run_id


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", default=None, help="Inspect existing completed run ID instead of launching a new build")
    args = parser.parse_args()
    run_id = asyncio.run(run_e2e(existing_run_id=args.run_id))
    print(f"Phase 11 Recruiter Acceptance PASSED for run_id={run_id}")
