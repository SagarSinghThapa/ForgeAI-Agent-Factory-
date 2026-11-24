"""Automated unit and security tests for the Safe Tool Registry."""

import csv
from pathlib import Path
import pytest
import httpx

from forge.tools.registry.calculator import CalculatorTool
from forge.tools.registry.current_date import CurrentDateTool
from forge.tools.registry.csv_lookup import CSVLookupTool
from forge.tools.registry.weather import PublicWeatherTool
from forge.core.errors import SecurityViolationError


@pytest.mark.asyncio
async def test_calculator_valid_arithmetic():
    calc = CalculatorTool()
    res = await calc.execute({"expression": "1450 * 4 + 580"})
    assert res.success is True
    assert res.result == 6380


@pytest.mark.asyncio
async def test_calculator_math_functions():
    calc = CalculatorTool()
    res = await calc.execute({"expression": "sqrt(16) + abs(-5)"})
    assert res.success is True
    assert res.result == 9.0

    res_round = await calc.execute({"expression": "round(10 / 3, 2)"})
    assert res_round.success is True
    assert res_round.result == 3.33


@pytest.mark.asyncio
async def test_calculator_division_by_zero():
    calc = CalculatorTool()
    res = await calc.execute({"expression": "100 / 0"})
    assert res.success is False
    assert "Division by zero" in res.error


@pytest.mark.asyncio
async def test_calculator_complexity_bomb_blocked():
    calc = CalculatorTool()
    # 26 nested additions: 26 constants + 25 binary ops = 51 nodes > 50 max
    expr = " + ".join(["1"] * 26)
    res = await calc.execute({"expression": expr})
    assert res.success is False
    assert "Expression complexity exceeded" in res.error


@pytest.mark.asyncio
async def test_calculator_code_injection_blocked():
    calc = CalculatorTool()

    # Attempt __import__
    res1 = await calc.execute({"expression": "__import__('os').system('dir')"})
    assert res1.success is False

    # Attempt eval
    res2 = await calc.execute({"expression": "eval('2 + 2')"})
    assert res2.success is False
    assert "not in the approved math whitelist" in res2.error

    # Attempt open
    res3 = await calc.execute({"expression": "open('test.txt')"})
    assert res3.success is False
    assert "not in the approved math whitelist" in res3.error

    # Attempt attribute access
    res4 = await calc.execute({"expression": "(1).__class__.__bases__"})
    assert res4.success is False
    assert "strictly forbidden" in res4.error


@pytest.mark.asyncio
async def test_current_date_tool():
    date_tool = CurrentDateTool()
    res = await date_tool.execute({})
    assert res.success is True
    assert "date" in res.result
    assert "iso" in res.result
    assert "day_of_week" in res.result
    assert res.result["timezone"] == "UTC"


@pytest.mark.asyncio
async def test_csv_lookup_valid(tmp_path: Path):
    csv_file = tmp_path / "spares.csv"
    with open(csv_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["part_no", "name", "stock", "price"])
        writer.writerow(["P-101", "Fuel Injector Nozzle", "12", "580.00"])
        writer.writerow(["P-104", "Exhaust Valve", "4", "1450.00"])

    tool = CSVLookupTool(allowed_root=tmp_path)
    res = await tool.execute({
        "csv_path": str(csv_file),
        "query": "Valve",
    })

    assert res.success is True
    assert res.result["total_matches"] == 1
    assert res.result["rows"][0]["part_no"] == "P-104"
    assert res.result["rows"][0]["_row_number"] == 2


@pytest.mark.asyncio
async def test_csv_lookup_path_traversal_blocked(tmp_path: Path):
    safe_dir = tmp_path / "safe"
    safe_dir.mkdir()

    outside_file = tmp_path / "secret.csv"
    outside_file.write_text("a,b\n1,2", encoding="utf-8")

    tool = CSVLookupTool(allowed_root=safe_dir)
    res = await tool.execute({
        "csv_path": str(outside_file),
        "query": "1",
    })

    assert res.success is False
    assert "Security violation" in res.error


@pytest.mark.asyncio
async def test_weather_ssrf_hostname_check():
    tool = PublicWeatherTool()

    # Rejection of unauthorized domain
    with pytest.raises(SecurityViolationError, match="Unauthorized hostname"):
        tool._verify_ssrf_safety("evil.com")

    # Rejection of loopback
    with pytest.raises(SecurityViolationError, match="Unauthorized hostname"):
        tool._verify_ssrf_safety("127.0.0.1")

    # Rejection of AWS metadata
    with pytest.raises(SecurityViolationError, match="Unauthorized hostname"):
        tool._verify_ssrf_safety("169.254.169.254")


@pytest.mark.asyncio
async def test_weather_mock_execution(monkeypatch):
    tool = PublicWeatherTool()

    # Mock DNS safety check to avoid real network call in tests
    monkeypatch.setattr(tool, "_verify_ssrf_safety", lambda host: None)

    async def mock_get(*args, **kwargs):
        class MockResponse:
            status_code = 200
            is_redirect = False
            def json(self):
                return {
                    "latitude": 1.3521,
                    "longitude": 103.8198,
                    "timezone": "UTC",
                    "current": {"temperature_2m": 29.5, "wind_speed_10m": 12.0},
                    "current_units": {"temperature_2m": "°C", "wind_speed_10m": "km/h"},
                }
        return MockResponse()

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    res = await tool.execute({"latitude": 1.3521, "longitude": 103.8198})
    assert res.success is True
    assert res.result["current"]["temperature_2m"] == 29.5
