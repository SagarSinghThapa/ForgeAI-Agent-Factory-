"""Playwright responsive, inspector, accessibility, and negative validation E2E tests for Phase 11."""

import asyncio
import os
import sys
import pytest
from playwright.sync_api import sync_playwright

FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:3000")
pytestmark = pytest.mark.browser_e2e


@pytest.fixture(scope="module", autouse=True)
def _windows_proactor():
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())


@pytest.mark.parametrize(
    "width,height",
    [(390, 844), (768, 1024), (1024, 768), (1440, 900)],
)
def test_phase11_responsive_viewports_and_clean_overlay(width: int, height: int):
    """Verify Orchestra Dark shell and views render with zero horizontal overflow at 390/768/1024/1440px."""
    page_errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": width, "height": height})
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        page.goto(FRONTEND_URL, wait_until="networkidle", timeout=15000)
        page.wait_for_selector("textarea#agent-brief-input", timeout=10000)

        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth <= document.documentElement.clientWidth"
        )
        assert overflow, f"Horizontal overflow detected at {width}x{height}"

        # On compact viewports (<1024px), open mobile menu before checking nav items
        if width < 1024:
            menu_btn = page.locator("button[aria-label='Open navigation menu']")
            assert menu_btn.is_visible()
            menu_btn.click()
            page.wait_for_timeout(300)

        # Navigate to My Agents directory and verify zero overflow there too
        page.locator("aside nav button:has-text('My Agents')").first.click()
        page.wait_for_selector("tbody tr", timeout=10000)

        composer_overflow = page.evaluate(
            "() => document.documentElement.scrollWidth <= document.documentElement.clientWidth"
        )
        assert composer_overflow, f"My Agents horizontal overflow at {width}x{height}"

        # Ensure no API key leaked into DOM
        html_content = page.content()
        assert "nvapi-" not in html_content

        # Ensure Next.js dev overlay reports zero errors
        portal_ok = page.evaluate("""() => {
            const portal = document.querySelector('nextjs-portal');
            if (!portal || !portal.shadowRoot) return true;
            const badge = portal.shadowRoot.querySelector('[data-next-badge]');
            return !badge || badge.getAttribute('data-error') !== 'true';
        }""")
        assert portal_ok
        browser.close()

    assert len(page_errors) == 0, f"Unexpected page errors at {width}x{height}: {page_errors}"


def test_phase11_inspector_drawers_and_all_workspace_sections():
    """Verify Knowledge Base, Evaluations, Reports, Blueprint, Optimization, and 440px Inspectors open/close cleanly."""
    page_errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        page.goto(f"{FRONTEND_URL}/?view=agents&run=demo_a_hr_policy", wait_until="networkidle")
        page.wait_for_selector("tbody tr", timeout=10000)

        # 1. Knowledge Base + Contextual Inspector (Screens 06 & 07)
        page.click("aside nav button:has-text('Knowledge Base')")
        page.wait_for_selector("text=Knowledge Base & Corpus Grounding", timeout=10000)
        page.click("button:has-text('Open Inspector')")
        page.wait_for_selector("aside[role='complementary']", timeout=5000)
        page.click("button[aria-label='Close inspector']")
        assert page.locator("aside[role='complementary']").count() == 0

        # 2. Quality Reports + Audit Inspector (Screens 12 & 13)
        page.click("aside nav button:has-text('Quality Reports')")
        page.wait_for_selector("text=Honest Evaluation & Verification Report", timeout=10000)
        page.click("button:has-text('Inspect Side Drawer')")
        page.wait_for_selector("aside[role='complementary']", timeout=5000)
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)
        assert page.locator("aside[role='complementary']").count() == 0

        # 3. Verify Stitch-aligned sidebar labels are visible
        assert page.locator("aside nav button:has-text('Factory Build Progress')").is_visible()
        assert page.locator("aside nav button:has-text('Evaluations Overview')").is_visible()
        assert page.locator("aside nav button:has-text('Agent Playground')").is_visible()

        # 4. Advanced Reviewer: Blueprint (Screen 14) & Optimization Diffs (Screen 15)
        page.click("aside nav button:has-text('Agent Blueprint')")
        page.wait_for_selector("text=Synthesized System Prompt", timeout=10000)
        page.click("aside nav button:has-text('Optimization Diffs')")
        page.wait_for_selector("text=Closed-Loop Optimization & Patch Diffs", timeout=10000)

        browser.close()

    assert len(page_errors) == 0, f"Unexpected page errors: {page_errors}"


def test_ui02_safe_markdown_rendering_and_xss_protection():
    """UI-02 Regression: verify Quality Reports renders semantic Markdown (headings, lists, tables, code) and strips unsafe raw HTML."""
    page_errors = []
    console_errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

        # Mock /api/runs/*/report to include rich GFM Markdown + unsafe HTML payloads
        sample_md = (
            "# Quality Report Title\n\n"
            "## Summary Section\n\n"
            "A paragraph with **bold** and *italic* and [safe link](https://example.com).\n\n"
            "- First item\n"
            "- Second item\n\n"
            "| Metric | Score |\n"
            "| :--- | :--- |\n"
            "| Groundedness | 100% |\n\n"
            "```json\n{\"status\": \"ok\"}\n```\n\n"
            "<script>window.__xss_triggered = true;</script>\n"
            "<img src=\"x\" onerror=\"window.__xss_img = true\" />\n"
        )

        def handle_report_route(route):
            route.fulfill(
                status=200,
                content_type="application/json",
                body=(
                    '{"quality_report": {"agent_name": "test_agent", "readiness_verdict": "ready", "overall_score": 1.0}, '
                    f'"markdown_report": {__import__("json").dumps(sample_md)}, '
                    f'"audit_memo": {__import__("json").dumps(sample_md)}}}'
                ),
            )

        page.route("**/api/runs/*/report*", handle_report_route)

        page.goto(f"{FRONTEND_URL}/?view=reports&run=demo_a_hr_policy", wait_until="networkidle", timeout=15000)
        page.wait_for_selector(".forge-markdown h1", timeout=10000)

        # Verify semantic HTML elements rendered
        assert page.locator(".forge-markdown h1:has-text('Quality Report Title')").is_visible()
        assert page.locator(".forge-markdown h2:has-text('Summary Section')").is_visible()
        assert page.locator(".forge-markdown ul li").count() >= 2
        assert page.locator(".forge-markdown table th:has-text('Metric')").is_visible()
        assert page.locator(".forge-markdown pre code").is_visible()
        assert page.locator(".forge-markdown a[href='https://example.com']").is_visible()

        # Verify unsafe HTML is stripped and never executed
        assert page.locator(".forge-markdown script").count() == 0
        assert page.locator(".forge-markdown img").count() == 0
        xss_triggered = page.evaluate("() => Boolean(window.__xss_triggered || window.__xss_img)")
        assert not xss_triggered

        browser.close()

    assert len(page_errors) == 0, f"Unexpected page errors: {page_errors}"
    assert len(console_errors) == 0, f"Unexpected console errors: {console_errors}"



def test_phase11_new_agent_composer_negative_validations():
    """Verify client-side validation blocks short brief, missing files, duplicate filenames, and unsupported formats."""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(f"{FRONTEND_URL}/?view=new", wait_until="networkidle")
        page.wait_for_selector("textarea#agent-brief-input", timeout=10000)

        # 1. Short brief rejected cleanly
        page.fill("textarea#agent-brief-input", "short")
        page.click("button:has-text('Clarify & Plan')")
        page.wait_for_selector("div[role='alert']:has-text('at least 15 characters')", timeout=5000)

        # 2. Missing files rejected cleanly
        page.fill(
            "textarea#agent-brief-input",
            "Build a policy assistant grounded strictly in uploaded reference files.",
        )
        page.click("button:has-text('Clarify & Plan')")
        page.wait_for_selector("div[role='alert']:has-text('Attach at least one corpus document')", timeout=5000)

        # 3. Unsupported extension rejected cleanly
        file_input = page.locator("input[type='file']")
        file_input.set_input_files(
            {"name": "malware.exe", "mimeType": "application/octet-stream", "buffer": b"MZ123"}
        )
        page.wait_for_selector("div[role='alert']:has-text('Unsupported file format')", timeout=5000)

        # 4. .log extension accepted cleanly (backend SUPPORTED_CORPUS_EXTENSIONS parity)
        file_input.set_input_files(
            {"name": "events.log", "mimeType": "text/plain", "buffer": b"2026-11-26 INFO Policy event"}
        )
        page.wait_for_selector("text=events.log", timeout=5000)

        # 5. Duplicate filename rejected cleanly
        file_input.set_input_files(
            {"name": "rules.txt", "mimeType": "text/plain", "buffer": b"Valid policy line."}
        )
        file_input.set_input_files(
            {"name": "rules.txt", "mimeType": "text/plain", "buffer": b"Duplicate file."}
        )
        page.wait_for_selector("div[role='alert']:has-text('Duplicate filename')", timeout=5000)

        browser.close()


def test_ui01_navigation_layout_stability_and_query_sync():
    """UI-01 Regression: verify stable layout (CLS=0, stable main bounds) and URL sync across navigation views."""
    page_errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        page.goto(FRONTEND_URL, wait_until="networkidle", timeout=15000)
        page.wait_for_selector("main", timeout=10000)

        # Performance layout shift observer
        page.evaluate("""() => {
            window.__clsScore = 0;
            const observer = new PerformanceObserver((list) => {
                for (const entry of list.getEntries()) {
                    if (!entry.hadRecentInput) {
                        window.__clsScore += entry.value;
                    }
                }
            });
            observer.observe({type: 'layout-shift', buffered: true});
        }""")

        views_to_test = [
            ("aside nav button:has-text('My Agents')", "agents"),
            ("aside nav button:has-text('Knowledge Base')", "knowledge"),
            ("aside nav button:has-text('Evaluations Overview')", "evals"),
            ("aside nav button:has-text('Agent Playground')", "playground"),
            ("aside nav button:has-text('Quality Reports')", "reports"),
            ("aside button:has-text('+ New Agent')", "new"),
        ]

        initial_bounds = page.locator("main").bounding_box()
        assert initial_bounds is not None
        initial_x = initial_bounds["x"]
        initial_width = initial_bounds["width"]

        for btn_selector, expected_view in views_to_test:
            btn = page.locator(btn_selector).first
            assert btn.is_visible()
            btn.click()
            page.wait_for_timeout(300)

            # Assert URL sync
            assert f"view={expected_view}" in page.url

            # Assert zero horizontal overflow and stable main container bounds
            bounds = page.locator("main").bounding_box()
            assert bounds is not None
            assert bounds["x"] == initial_x, f"Horizontal position shift on {expected_view}"
            assert bounds["width"] == initial_width, f"Width shift on {expected_view}"

            overflow = page.evaluate(
                "() => document.documentElement.scrollWidth <= document.documentElement.clientWidth"
            )
            assert overflow, f"Horizontal overflow on {expected_view}"

        # Layout shift score must remain 0
        cls_score = page.evaluate("() => window.__clsScore || 0")
        assert cls_score == 0, f"Unexpected cumulative layout shift: {cls_score}"

        browser.close()

    assert len(page_errors) == 0, f"Unexpected page errors: {page_errors}"


def test_ui02_safe_markdown_rendering_and_xss_protection():
    """UI-02 Regression: verify Quality Reports renders semantic Markdown (headings, lists, tables, code) and strips unsafe raw HTML."""
    page_errors = []
    console_errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

        # Mock /api/runs/*/report to include rich GFM Markdown + unsafe HTML payloads
        sample_md = (
            "# Quality Report Title\n\n"
            "## Summary Section\n\n"
            "A paragraph with **bold** and *italic* and [safe link](https://example.com).\n\n"
            "- First item\n"
            "- Second item\n\n"
            "| Metric | Score |\n"
            "| :--- | :--- |\n"
            "| Groundedness | 100% |\n\n"
            "```json\n{\"status\": \"ok\"}\n```\n\n"
            "<script>window.__xss_triggered = true;</script>\n"
            "<img src=\"x\" onerror=\"window.__xss_img = true\" />\n"
        )

        def handle_report_route(route):
            route.fulfill(
                status=200,
                content_type="application/json",
                body=(
                    '{"quality_report": {"agent_name": "test_agent", "readiness_verdict": "ready", "overall_score": 1.0}, '
                    f'"markdown_report": {__import__("json").dumps(sample_md)}, '
                    f'"audit_memo": {__import__("json").dumps(sample_md)}}}'
                ),
            )

        page.route("**/api/runs/*/report*", handle_report_route)

        page.goto(f"{FRONTEND_URL}/?view=reports&run=demo_a_hr_policy", wait_until="networkidle", timeout=15000)
        page.wait_for_selector(".forge-markdown h1", timeout=10000)

        # Verify semantic HTML elements rendered
        assert page.locator(".forge-markdown h1:has-text('Quality Report Title')").is_visible()
        assert page.locator(".forge-markdown h2:has-text('Summary Section')").is_visible()
        assert page.locator(".forge-markdown ul li").count() >= 2
        assert page.locator(".forge-markdown table th:has-text('Metric')").is_visible()
        assert page.locator(".forge-markdown pre code").is_visible()
        assert page.locator(".forge-markdown a[href='https://example.com']").is_visible()

        # Verify unsafe HTML is stripped and never executed
        assert page.locator(".forge-markdown script").count() == 0
        assert page.locator(".forge-markdown img").count() == 0
        xss_triggered = page.evaluate("() => Boolean(window.__xss_triggered || window.__xss_img)")
        assert not xss_triggered

        browser.close()

    assert len(page_errors) == 0, f"Unexpected page errors: {page_errors}"
    assert len(console_errors) == 0, f"Unexpected console errors: {console_errors}"


