"""Automated Playwright regression test verifying that expanding evaluation case accordions
does not trigger React child object rendering errors or the Next.js development error overlay.
"""

import asyncio
import pytest
from playwright.sync_api import sync_playwright

BASE_URL = "http://localhost:3000"
pytestmark = pytest.mark.browser_e2e


@pytest.fixture(scope="module", autouse=True)
def setup_windows_event_loop():
    """Ensure Windows uses ProactorEventLoop for Playwright subprocesses."""
    import sys
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())


def test_eval_case_accordion_renders_without_react_errors():
    """Test that expanding evaluation case accordions cleanly renders structured expected facts

    without throwing 'Objects are not valid as a React child' or showing Next.js '1 Issue' badge.
    """
    page_errors = []
    console_errors = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

        # 1. Navigate to dashboard
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)

        # 2. Select Evaluations Overview from sidebar navigation
        page.click("aside nav button:has-text('Evaluations Overview')")
        page.wait_for_timeout(1000)

        # 3. Switch to Development Partition
        page.click("div:has-text('Active Development Partition (75%)')")
        page.wait_for_timeout(1000)

        # 4. Expand first 3 cases
        cases = page.locator("div.space-y-3 > div")
        assert cases.count() > 0, "Expected evaluation cases to be rendered in the table"

        for i in range(min(3, cases.count())):
            case_el = cases.nth(i)
            case_el.click()
            page.wait_for_timeout(500)

            # Verify Expected Facts section renders text, not [object Object]
            expected_facts_ul = case_el.locator("ul")
            if expected_facts_ul.count() > 0:
                facts_text = expected_facts_ul.inner_text()
                assert "[object Object]" not in facts_text, f"Case {i} rendered [object Object] in expected facts"
                assert len(facts_text.strip()) > 0, f"Case {i} expected facts text should not be empty"

            # Close ContextualInspector drawer if opened
            close_btn = page.locator("button[aria-label='Close inspector']")
            if close_btn.count() > 0 and close_btn.first.is_visible():
                close_btn.first.click()
                page.wait_for_timeout(200)

        # 5. Check Next.js dev overlay indicator state
        dev_indicator = page.evaluate("""
            () => {
                const portal = document.querySelector('nextjs-portal');
                if (!portal || !portal.shadowRoot) return { found: false };
                const root = portal.shadowRoot;
                const badge = root.querySelector('[data-next-badge]');
                const issuesPill = root.querySelector('[data-issues], [data-issues-open], [data-issues-count]');
                return {
                    found: true,
                    isError: badge ? badge.getAttribute('data-error') : null,
                    hasIssuesPill: issuesPill !== null,
                    issuesText: issuesPill ? issuesPill.textContent : ""
                };
            }
        """)

        # If running in dev mode, badge must NOT be in error state
        if dev_indicator.get("found"):
            assert dev_indicator.get("isError") != "true", (
                f"Next.js dev indicator badge is in error state: {dev_indicator}"
            )
            assert "Issue" not in dev_indicator.get("issuesText", ""), (
                f"Next.js dev indicator displays issues pill: {dev_indicator.get('issuesText')}"
            )

        browser.close()

    # 6. Strict assertion on zero errors
    react_child_errors = [e for e in page_errors if "Objects are not valid as a React child" in e]
    assert len(react_child_errors) == 0, f"Encountered React child rendering error: {react_child_errors}"
    assert len(page_errors) == 0, f"Unexpected page errors during accordion expansion: {page_errors}"
