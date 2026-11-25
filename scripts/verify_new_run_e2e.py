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
    test_run_id = f"college_placement_verified_{int(time.time())}"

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
        await page.wait_for_selector("table", timeout=10000)

        print("2. Opening Launch New Agent Run form ...")
        await page.click("text=+ Launch New Agent Run")
        await page.wait_for_selector("text=Launch Unattended Agent Factory Run", timeout=5000)

        print(f"3. Filling Run ID '{test_run_id}', brief, and uploading 3 TXT documents ...")
        await page.fill("input[placeholder*='logistics_fleet_dispatcher']", test_run_id)
        await page.fill("textarea", brief_text)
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

        # Wait for completion or failure (poll UI)
        print("5. Waiting for pipeline execution stages to advance and complete ...")
        await page.wait_for_selector("text=All 9 Stages Verified", timeout=30000)
        await page.wait_for_timeout(1000)

        await page.screenshot(
            path="artifacts/debug_screenshots/new_run_control_room_complete.png",
            full_page=True,
        )

        # Check Control Room text
        ctrl_text = await page.inner_text("main")
        assert "Pipeline Error:" not in ctrl_text, "Unexpected Pipeline Error shown in UI!"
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

        # Check Next.js dev overlay has 0 issues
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

        print("7. Inspecting backend artifacts on disk ...")
        out_dir = Path("artifacts/runs") / test_run_id
        ingestion = json.loads((out_dir / "ingestion_manifest.json").read_text(encoding="utf-8"))
        manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
        status_json = json.loads((out_dir / "run_status.json").read_text(encoding="utf-8"))

        print("Run ID:", test_run_id)
        print("Run Status JSON:", status_json.get("status"))
        print("Total Docs Indexed:", ingestion.get("total_docs"))
        print("Total Chunks:", ingestion.get("total_chunks"))
        print("Stages Recorded:", [s["stage"] for s in manifest.get("stages", [])])
        print("Dev Pass Rate:", manifest.get("final_dev_pass_rate"))
        print("Held-Out Pass Rate:", manifest.get("held_out_pass_rate"))
        print("Readiness Verdict:", manifest.get("readiness_verdict"))
        print("Portal Info:", portal_info)
        print("Page Errors:", page_errors)
        print("Console Errors:", console_errors)

        assert status_json.get("status") == "completed"
        assert ingestion.get("total_docs") == 3
        assert portal_info.get("badgeError") == "false"
        assert len(page_errors) == 0

        await browser.close()
        return test_run_id


if __name__ == "__main__":
    run_id = asyncio.run(run_e2e())
    print(f"E2E Verification PASSED for run_id={run_id}")
