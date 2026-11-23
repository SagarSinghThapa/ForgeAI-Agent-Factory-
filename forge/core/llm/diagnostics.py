import asyncio
import sys
from forge.core.config import settings
from forge.core.llm.nemotron import NVIDIANemotronClient
from forge.core.llm.ollama import OllamaClient


async def run_diagnostics():
    """Runs connectivity and readiness diagnostics across all configured providers."""
    print("=" * 70)
    print(" FORGE AI — LLM PROVIDER CONNECTIVITY DIAGNOSTICS")
    print("=" * 70)
    print(f"Active Selected Provider: {settings.llm_provider.value.upper()}")
    print("-" * 70)

    # 1. Probe NVIDIA Nemotron
    nemotron = NVIDIANemotronClient()
    print(f"Probing NVIDIA Nemotron ({nemotron.base_url})...")
    nemotron_report = await nemotron.check_health()
    print(f"  • Status:           {nemotron_report.status.value}")
    print(f"  • Configured Model: {nemotron_report.configured_model}")
    if nemotron_report.latency_ms is not None:
        print(f"  • Latency:          {nemotron_report.latency_ms:.1f} ms")
    if nemotron_report.available_models:
        print(f"  • Available Models: {len(nemotron_report.available_models)} detected (e.g. {', '.join(nemotron_report.available_models[:3])})")
    if nemotron_report.error_detail:
        print(f"  • Diagnostic Detail: {nemotron_report.error_detail}")

    print("-" * 70)

    # 2. Probe Local Ollama
    ollama = OllamaClient()
    print(f"Probing Local Ollama ({ollama.root_url})...")
    ollama_report = await ollama.check_health()
    print(f"  • Status:           {ollama_report.status.value}")
    print(f"  • Configured Model: {ollama_report.configured_model}")
    if ollama_report.latency_ms is not None:
        print(f"  • Latency:          {ollama_report.latency_ms:.1f} ms")
    if ollama_report.available_models:
        print(f"  • Installed Models: {', '.join(ollama_report.available_models)}")
    if ollama_report.error_detail:
        print(f"  • Diagnostic Detail: {ollama_report.error_detail}")

    print("=" * 70)

    # Summary
    if settings.llm_provider == "nemotron" and nemotron_report.status != "ONLINE":
        print("⚠️  WARNING: Active provider NEMOTRON is not ONLINE.")
        print("   If you have an NVIDIA API key, add it to your .env file as:")
        print("   NVIDIA_API_KEY=nvapi-...")
    elif settings.llm_provider == "ollama" and ollama_report.status != "ONLINE":
        print("⚠️  WARNING: Active provider OLLAMA is not ONLINE.")
        print("   Start the local Ollama daemon: 'ollama serve' and pull model: 'ollama pull " + settings.ollama_model + "'")
    else:
        print(f"✓ Active provider ({settings.llm_provider.value}) is verified and operational.")
    print("=" * 70)

    return nemotron_report, ollama_report


if __name__ == "__main__":
    asyncio.run(run_diagnostics())
