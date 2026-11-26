"""Playwright browser and status mapping regression tests for Issue 2 (Readiness Badges)."""

import sys
import asyncio
import pytest
from playwright.sync_api import sync_playwright

FRONTEND_URL = "http://localhost:3000"
pytestmark = pytest.mark.browser_e2e


def test_fleet_history_displays_persisted_readiness_verdicts():
    """Verify that Fleet History table displays persisted readiness verdict ('Needs Human Review'),

    never deriving 'Validated High Confidence' merely from dev pass rate >= 85%.
    """
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})

        page.goto(f"{FRONTEND_URL}/?view=agents", wait_until="networkidle")
        page.wait_for_selector("tbody tr", timeout=10000)

        # Query all rows in tbody
        rows = page.query_selector_all("tbody tr")
        assert len(rows) >= 3, f"Expected at least 3 demonstration rows, got {len(rows)}"

        row_data = {}
        for row in rows:
            text = row.inner_text()
            lines = [l.strip() for l in text.splitlines() if l.strip()]
            for rid in ["demo_a_hr_policy", "demo_b_maritime_spares", "demo_c_healthcare_clinic"]:
                if rid in lines:
                    row_data[rid] = lines

        assert "demo_a_hr_policy" in row_data, "demo_a_hr_policy row not found"
        assert "demo_b_maritime_spares" in row_data, "demo_b_maritime_spares row not found"
        assert "demo_c_healthcare_clinic" in row_data, "demo_c_healthcare_clinic row not found"

        # Check Demo A (48% held-out) - MUST be Needs Human Review, NOT Validated High Confidence
        demo_a_lines = row_data["demo_a_hr_policy"]
        assert "Validated High Confidence" not in demo_a_lines, (
            f"Misleading badge on Demo A (48% held-out): {demo_a_lines}"
        )
        assert "Needs Human Review" in demo_a_lines, (
            f"Expected 'Needs Human Review' on Demo A, got: {demo_a_lines}"
        )

        # Check Demo B (56% held-out) - MUST be Needs Human Review, NOT Validated High Confidence
        demo_b_lines = row_data["demo_b_maritime_spares"]
        assert "Validated High Confidence" not in demo_b_lines, (
            f"Misleading badge on Demo B (56% held-out): {demo_b_lines}"
        )
        assert "Needs Human Review" in demo_b_lines, (
            f"Expected 'Needs Human Review' on Demo B, got: {demo_b_lines}"
        )

        # Check Demo C (60% held-out) - MUST be Needs Human Review, NOT Validated High Confidence
        demo_c_lines = row_data["demo_c_healthcare_clinic"]
        assert "Validated High Confidence" not in demo_c_lines, (
            f"Misleading badge on Demo C (60% held-out): {demo_c_lines}"
        )
        assert "Needs Human Review" in demo_c_lines, (
            f"Expected 'Needs Human Review' on Demo C, got: {demo_c_lines}"
        )

        browser.close()


def test_readiness_badge_warning_styling_and_icons():
    """Verify that 'Needs Human Review' badges use warning rose/red styling and alert triangle icons."""
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})

        page.goto(f"{FRONTEND_URL}/?view=agents", wait_until="networkidle")
        page.wait_for_selector("tbody tr", timeout=10000)

        # Locate the readiness status cells in tbody (direct child span)
        status_badges = page.query_selector_all("tbody tr td:nth-child(5) > span")
        assert len(status_badges) >= 3, "Expected at least 3 status badges"

        for badge in status_badges:
            badge_text = badge.inner_text().strip()
            class_attr = badge.get_attribute("class") or ""

            if badge_text == "Needs Human Review":
                assert "text-rose-400" in class_attr, f"Expected text-rose-400 in class, got: {class_attr}"
                assert "bg-rose-500" in class_attr, f"Expected bg-rose-500 in class, got: {class_attr}"

                # Verify alert-triangle SVG icon is present
                svg = badge.query_selector("svg")
                assert svg is not None, "AlertTriangle SVG icon missing inside badge"
                svg_class = svg.get_attribute("class") or ""
                assert "h-3" in svg_class and "w-3" in svg_class

        browser.close()


def test_artifact_count_is_decoupled_from_readiness_status():
    """Verify that artifact counts are displayed in their own separate column, independent of readiness."""
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})

        page.goto(f"{FRONTEND_URL}/?view=agents", wait_until="networkidle")
        page.wait_for_selector("tbody tr", timeout=10000)

        # Verify headers
        headers_upper = [th.inner_text().strip().upper() for th in page.query_selector_all("thead th")]
        assert "READINESS STATUS" in headers_upper
        assert "ARTIFACTS" in headers_upper

        # Verify column 6 has artifact count with 'files' suffix for every row
        # and >= 40 files for the 3 completed demonstration packages
        rows = page.query_selector_all("tbody tr")
        assert len(rows) >= 3

        demo_counts = {}
        for row in rows:
            row_text = row.inner_text()
            cell = row.query_selector("td:nth-child(6)")
            assert cell is not None
            text = cell.inner_text().strip()
            assert "files" in text
            count_str = text.replace("files", "").strip()
            assert count_str.isdigit()
            count_val = int(count_str)
            assert count_val >= 0
            for rid in ["demo_a_hr_policy", "demo_b_maritime_spares", "demo_c_healthcare_clinic"]:
                if rid in row_text:
                    demo_counts[rid] = count_val

        assert len(demo_counts) == 3
        for rid, count_val in demo_counts.items():
            assert count_val >= 40, f"Expected >= 40 files for {rid}, got {count_val}"

        browser.close()
