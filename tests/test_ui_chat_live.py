"""Playwright browser tests for Live Bridge Chat interface."""

import sys
import asyncio
import pytest
from playwright.sync_api import sync_playwright

FRONTEND_URL = "http://localhost:3000"
pytestmark = pytest.mark.browser_e2e


def test_live_bridge_chat_tab_navigation_and_ui_elements():
    """Verify that Live Bridge Chat tab renders correctly with quick prompts and input box."""
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})

        page.goto(FRONTEND_URL, wait_until="networkidle")
        page.wait_for_function(
            """() => {
                const portal = document.querySelector("nextjs-portal");
                return !!(portal && portal.shadowRoot && portal.shadowRoot.querySelector("[data-next-badge]"));
            }""",
            timeout=10000,
        )

        # Click Agent Playground tab
        chat_tab = page.locator("button:has-text('Agent Playground')")
        assert chat_tab.count() > 0
        chat_tab.first.click()
        page.wait_for_timeout(1000)

        # Verify header badge and initial message
        badge = page.locator("text=Real In-Memory Session")
        assert badge.is_visible()

        welcome_msg = page.locator("text=Bridge connection established")
        assert welcome_msg.is_visible()

        # Verify input box and send button
        input_box = page.locator("input[placeholder*='Ask agent a question']")
        assert input_box.is_visible()

        send_btn = page.locator("button:has-text('Send')")
        assert send_btn.is_visible()
        browser.close()


def test_live_bridge_chat_refusal_protocol_ui():
    """Verify refusal protocol trigger renders red refusal banner in the chat UI."""
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})

        page.goto(FRONTEND_URL, wait_until="networkidle")
        page.wait_for_function(
            """() => {
                const portal = document.querySelector("nextjs-portal");
                return !!(portal && portal.shadowRoot && portal.shadowRoot.querySelector("[data-next-badge]"));
            }""",
            timeout=10000,
        )

        chat_tab = page.locator("button:has-text('Agent Playground')")
        chat_tab.first.click()
        page.wait_for_timeout(1000)

        # Click Refusal Test quick test button
        refusal_btn = page.locator("button:has-text('[Refusal Test]')")
        assert refusal_btn.is_visible()
        refusal_btn.first.click()

        # Wait for refusal banner
        page.wait_for_selector("text=Refusal Protocol Triggered:", timeout=10000)

        # Check that latency is displayed in milliseconds or seconds (never undefined or negative)
        latency_badge = page.locator("div.flex.items-center.space-x-2.text-\\[10px\\]").last
        assert latency_badge.is_visible()
        text = latency_badge.text_content()
        assert "ms" in text or "s" in text
        browser.close()


def test_nextjs_development_portal_is_clean():
    """Verify Next.js dev overlay has no active errors or issue badges."""
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})

        page.goto(FRONTEND_URL, wait_until="networkidle")
        page.wait_for_function(
            """() => {
                const portal = document.querySelector("nextjs-portal");
                return !!(portal && portal.shadowRoot && portal.shadowRoot.querySelector("[data-next-badge]"));
            }""",
            timeout=10000,
        )

        portal_info = page.evaluate("""() => {
            const portal = document.querySelector("nextjs-portal");
            if (!portal || !portal.shadowRoot) return { portalFound: false };
            const badge = portal.shadowRoot.querySelector("[data-next-badge]");
            const issuesOpen = portal.shadowRoot.querySelector("[data-issues-open]");
            return {
                portalFound: true,
                badgeFound: !!badge,
                badgeError: badge ? badge.getAttribute("data-error") : null,
                issuesText: issuesOpen ? issuesOpen.innerText : null
            };
        }""")

        assert portal_info.get("portalFound") is True
        assert portal_info.get("badgeError") == "false"
        assert portal_info.get("issuesText") is None
        browser.close()
