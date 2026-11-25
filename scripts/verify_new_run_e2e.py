"""Real End-to-End Browser Verification for New Agent Run Creation (College Placement Assistant)."""

import asyncio
import json
from pathlib import Path
import time
from playwright.async_api import async_playwright

FRONTEND_URL = "http://localhost:3000"
API_URL = "http://127.0.0.1:8000/api"
SOURCE_DIR = Path("artifacts/runs/college_placement_assistant")


async def run_e2e():
    brief_text = (SOURCE_DIR / "BRIEF.md").read_text(encoding="utf-8").strip()
    doc_files = [
        str((SOURCE_DIR / "documents" / "internship_rules.txt").resolve()),
        str((SOURCE_DIR / "documents" / "offer_guidelines.txt").resolve()),
        str((SOURCE_DIR / "documents" / "placement_policy.txt").resolve()),
    ]
    test_run_id = f"college_placement_nemotron_{int(time.time())}"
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

        print(f"1. Navigating to {FRONTEND_URL} ...")
        await page.goto(FRONTEND_URL, wait_until="networkidle")
        await page.wait_for_selector("tbody tr", timeout=15000)

        print("2. Opening Launch New Agent Run form ...")
        await page.click("text=+ Launch New Agent Run")
        await page.wait_for_selector("text=Launch Unattended Agent Factory Run", timeout=5000)

        print(f"3. Filling Run ID '{test_run_id}', selecting NVIDIA Nemotron 3.5 Lightning, and uploading 3 TXT documents ...")
        await page.fill("input[placeholder*='logistics_fleet_dispatcher']", test_run_id)
        await page.fill("textarea", brief_text)
        await page.locator("select:has(option[value='nemotron::nvidia/nemotron-3.5-lightning-30b-a3b'])").select_option(
            "nemotron::nvidia/nemotron-3.5-lightning-30b-a3b"
        )
        await page.set_input_files("input[type='file']", doc_files)
        await page.wait_for_selector("text=internship_rules.txt", timeout=5000)
        await page.wait_for_selector("text=offer_guidelines.txt", timeout=5000)
        await page.wait_for_selector("text=placement_policy.txt", timeout=5000)

        await page.screenshot(
            path="artifacts/debug_screenshots/new_run_launcher_filled.png",
            full_page=True,
        )

        print("4. Submitting form to POST /api/runs ...")
        await page.click("button:has-text('Start Agent Synthesis')")

        # Should switch automatically to Control Room tab
        await page.wait_for_selector("text=Lifecycle Execution Stepper", timeout=10000)
        await page.wait_for_selector(f"h2:has-text('{test_run_id}')", timeout=10000)

        # Wait for completion or failure within bounded 600s budget (poll UI)
        print("5. Waiting for Nemotron-assisted 9-stage pipeline execution (budget <= 600s) ...")
        await page.locator("text=All 9 Stages Verified").or_(page.locator("text=Pipeline Error:")).first.wait_for(
            timeout=600000
        )
        await page.wait_for_timeout(1000)

        await page.screenshot(
            path="artifacts/debug_screenshots/new_run_control_room_complete.png",
            full_page=True,
        )

        # Check Control Room text
        ctrl_text = await page.inner_text("main")
        assert "Pipeline Error:" not in ctrl_text, f"Pipeline Error shown in UI! Preserved under artifacts/runs/{test_run_id}"
        assert "SameFileError" not in ctrl_text
        assert "completed" in ctrl_text.lower()

        # Check Groundability tab
        print("6. Inspecting Groundability tab for newly created run ...")
        await page.click("button:has-text('Groundability')")
        await page.wait_for_selector("text=Overall Feasibility", timeout=10000)
        await page.screenshot(
            path="artifacts/debug_screenshots/new_run_groundability.png",
            full_page=True,
        )

        # Check Live Bridge Chat (grounded query + refusal query)
        print("7. Testing Live Bridge Chat grounded answer + refusal protocol ...")
        await page.click("button:has-text('Live Bridge Chat')")
        await page.wait_for_selector("input[placeholder*='Ask agent a question']", timeout=10000)
        chat_input = page.locator("input[placeholder*='Ask agent a question']")
        send_btn = page.locator("button:has-text('Send')")

        await chat_input.fill("What minimum CGPA is required for campus placement drives?")
        await send_btn.click()
        await page.wait_for_selector("text=7.0", timeout=45000)
        await page.wait_for_selector("text=placement_policy.txt", timeout=15000)

        await chat_input.fill("What guaranteed minimum salary package is promised to CSE students?")
        await send_btn.click()
        await page.wait_for_selector("text=Refusal", timeout=45000)

        # Check Next.js dev overlay has 0 issues
        await page.wait_for_function(
            """() => {
                const portal = document.querySelector("nextjs-portal");
                return !!(portal && portal.shadowRoot && portal.shadowRoot.querySelector("[data-next-badge]"));
            }""",
            timeout=10000,
        )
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

        print("8. Inspecting backend artifacts & standalone runnable_agent on disk ...")
        out_dir = Path("artifacts/runs") / test_run_id
        ingestion = json.loads((out_dir / "ingestion_manifest.json").read_text(encoding="utf-8"))
        manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
        status_json = json.loads((out_dir / "run_status.json").read_text(encoding="utf-8"))
        eval_ds = json.loads((out_dir / "evaluation_dataset.json").read_text(encoding="utf-8"))
        q_report = json.loads((out_dir / "quality_report.json").read_text(encoding="utf-8"))

        # Verify standalone runnable_agent bundle loads & executes
        from forge.generator.models import AgentDefinition
        from forge.ingestion.indexer import BM25Index
        from forge.retrieval.hybrid import HybridRetriever
        from forge.runner.runner import AgentRunner

        runnable_dir = out_dir / "runnable_agent"
        assert (runnable_dir / "run.py").exists()
        agent_def = AgentDefinition.load(runnable_dir / "agent_definition.json")
        bm25 = BM25Index.load(runnable_dir / "index.json")
        standalone_runner = AgentRunner(agent_def=agent_def, retriever=HybridRetriever(index=bm25))
        standalone_trace = await standalone_runner.run_turn("What is the minimum CGPA for placement drives?")
        assert "7.0" in standalone_trace.response.response

        wall_sec = round(time.perf_counter() - started_at, 2)
        print("Run ID:", test_run_id)
        print("Wall Time (s):", wall_sec)
        print("Run Status JSON:", status_json.get("status"))
        print("Execution Mode:", manifest.get("execution_mode"))
        print("Provider / Model:", manifest.get("provider"), manifest.get("model_name"))
        print("LLM Calls / Retries / Latency ms:", manifest.get("llm_calls_count"), manifest.get("retry_count"), manifest.get("llm_latency_ms"))
        print("Token Usage:", manifest.get("token_usage"))
        print("Fallback Used:", manifest.get("fallback_used"))
        print("Total Docs Indexed:", ingestion.get("total_docs"))
        print("Total Chunks:", ingestion.get("total_chunks"))
        print("Eval Cases (dev / held_out):", len(eval_ds.get("cases", [])), len(eval_ds.get("held_out_cases", [])))
        print("Stages Recorded:", [s["stage"] for s in manifest.get("stages", [])])
        print("Dev Pass Rate:", manifest.get("final_dev_pass_rate"))
        print("Held-Out Pass Rate:", manifest.get("held_out_pass_rate"))
        print("Readiness Verdict:", manifest.get("readiness_verdict"), "(Report:", q_report.get("readiness_verdict"), ")")
        print("Portal Info:", portal_info)
        print("Page Errors:", page_errors)
        print("Console Errors:", console_errors)

        assert status_json.get("status") == "completed"
        assert manifest.get("execution_mode") == "model_assisted"
        assert manifest.get("provider") == "nemotron"
        assert manifest.get("llm_calls_count", 0) > 0
        assert manifest.get("fallback_used") is False
        assert len(eval_ds.get("cases", [])) + len(eval_ds.get("held_out_cases", [])) >= 20
        assert ingestion.get("total_docs") == 3
        assert portal_info.get("badgeError") == "false"
        assert len(page_errors) == 0

        await browser.close()
        return test_run_id


if __name__ == "__main__":
    run_id = asyncio.run(run_e2e())
    print(f"E2E Verification PASSED for run_id={run_id}")
