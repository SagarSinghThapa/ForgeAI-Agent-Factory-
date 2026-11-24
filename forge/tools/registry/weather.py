"""Open-Meteo public weather tool with strict SSRF defense and hostname allowlisting."""

import ipaddress
import socket
from typing import Any, Dict, List, Optional
import httpx
from pydantic import Field

from forge.core.errors import SecurityViolationError
from forge.tools.base import BaseTool, ToolParameterSchema, ToolResult


class WeatherInput(ToolParameterSchema):
    """Input parameters for public weather forecast queries."""

    latitude: float = Field(..., ge=-90.0, le=90.0, description="Geographic latitude (-90 to 90)")
    longitude: float = Field(..., ge=-180.0, le=180.0, description="Geographic longitude (-180 to 180)")
    current: Optional[List[str]] = Field(
        default=None,
        description="Variables to retrieve (e.g. ['temperature_2m', 'wind_speed_10m', 'weather_code'])",
    )


class PublicWeatherTool(BaseTool):
    """Fetches keyless real-time weather forecasts from Open-Meteo with strict SSRF defenses."""

    name: str = "public_weather_api"
    description: str = "Query current weather, temperature, wind conditions, and weather codes by latitude and longitude."
    input_schema = WeatherInput

    ALLOWED_HOST = "api.open-meteo.com"
    API_URL = "https://api.open-meteo.com/v1/forecast"
    TIMEOUT_SECONDS = 5.0

    async def _execute_impl(self, arguments: Dict[str, Any]) -> ToolResult:
        lat = arguments.get("latitude")
        lon = arguments.get("longitude")
        current_vars = arguments.get("current") or [
            "temperature_2m",
            "relative_humidity_2m",
            "wind_speed_10m",
            "weather_code",
        ]

        # 1. SSRF Guard: Validate Hostname and DNS Resolution
        try:
            self._verify_ssrf_safety(self.ALLOWED_HOST)
        except SecurityViolationError as sec_err:
            return ToolResult(success=False, error=f"SSRF Security Violation: {sec_err}")

        # 2. Build parameter payload
        params = {
            "latitude": lat,
            "longitude": lon,
            "current": ",".join(current_vars),
            "timezone": "UTC",
        }

        # 3. Execute HTTP GET with strict controls: follow_redirects=False, timeout=5s
        try:
            async with httpx.AsyncClient(
                timeout=self.TIMEOUT_SECONDS, follow_redirects=False
            ) as client:
                resp = await client.get(self.API_URL, params=params)

                # Check if unexpected redirect occurred
                if resp.is_redirect:
                    return ToolResult(
                        success=False,
                        error="SSRF Guard: Disallowed HTTP redirect received from weather endpoint",
                    )

                if resp.status_code != 200:
                    return ToolResult(
                        success=False,
                        error=f"Weather API returned HTTP {resp.status_code}: {resp.text[:200]}",
                    )

                data = resp.json()
                return ToolResult(
                    success=True,
                    result={
                        "latitude": data.get("latitude"),
                        "longitude": data.get("longitude"),
                        "timezone": data.get("timezone"),
                        "current": data.get("current"),
                        "current_units": data.get("current_units"),
                    },
                )
        except httpx.TimeoutException:
            return ToolResult(success=False, error="Weather API request timed out (5s limit)")
        except Exception as exc:
            return ToolResult(success=False, error=f"Weather request failed: {exc}")

    def _verify_ssrf_safety(self, hostname: str) -> None:
        """Verify that target hostname is strictly whitelisted and resolves to public IPs."""
        if hostname.lower() != self.ALLOWED_HOST:
            raise SecurityViolationError(f"Unauthorized hostname '{hostname}'. Only '{self.ALLOWED_HOST}' is allowed.")

        # Resolve DNS and check each IP
        try:
            addr_info = socket.getaddrinfo(hostname, 443, socket.AF_UNSPEC, socket.SOCK_STREAM)
        except socket.gaierror as e:
            raise SecurityViolationError(f"DNS resolution failed for {hostname}: {e}")

        for item in addr_info:
            ip_str = item[4][0]
            try:
                ip_obj = ipaddress.ip_address(ip_str)
                if (
                    ip_obj.is_private
                    or ip_obj.is_loopback
                    or ip_obj.is_link_local
                    or ip_obj.is_reserved
                    or ip_obj.is_multicast
                ):
                    raise SecurityViolationError(
                        f"SSRF defense: Hostname {hostname} resolved to dangerous/internal IP {ip_str}"
                    )
            except ValueError:
                raise SecurityViolationError(f"Invalid IP address resolved: {ip_str}")
