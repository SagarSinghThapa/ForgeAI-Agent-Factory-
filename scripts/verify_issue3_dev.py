import os
from playwright.sync_api import sync_playwright

def verify():
    os.makedirs("artifacts/debug_screenshots", exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        console_logs = []
        page_errors = []
        page.on("console", lambda m: console_logs.append(f"[{m.type}] {m.text}"))
        page.on("pageerror", lambda e: page_errors.append(str(e)))

        print("Navigating to http://localhost:3000/ ...")
        page.goto("http://localhost:3000/", wait_until="networkidle")
        page.wait_for_timeout(2000)

        print("Navigating to Evaluation Suite...")
        page.click("header nav button:has-text('Evaluation Suite')")
        page.wait_for_timeout(1000)

        print("Switching to Development Partition...")
        page.click("div:has-text('Active Development Partition (75%)')")
        page.wait_for_timeout(1000)

        print("Expanding first case accordion...")
        first_case = page.locator("div.space-y-3 > div").first
        first_case.click()
        page.wait_for_timeout(2000)

        page.screenshot(path="artifacts/debug_screenshots/issue3_after_dev_fix.png")
        print("Captured screenshot: artifacts/debug_screenshots/issue3_after_dev_fix.png")

        # Inspect portal indicator
        indicator_status = page.evaluate("""
            () => {
                const portal = document.querySelector('nextjs-portal');
                if (!portal || !portal.shadowRoot) return { found: false };
                const root = portal.shadowRoot;
                const badge = root.querySelector('[data-next-badge]');
                const issuesPill = root.querySelector('[data-issues], [data-issues-open], [data-issues-count]');
                return {
                    found: true,
                    isError: badge ? badge.getAttribute('data-error') : null,
                    isErrorExpanded: badge ? badge.getAttribute('data-error-expanded') : null,
                    hasIssuesPill: issuesPill !== null,
                    issuesText: issuesPill ? issuesPill.textContent : ""
                };
            }
        """)
        print(f"\n--- Dev Indicator Status ---")
        print(indicator_status)

        browser.close()

    print("\n--- Page Errors ---")
    print(page_errors)

if __name__ == "__main__":
    verify()
