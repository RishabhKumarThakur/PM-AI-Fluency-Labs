import json
from pathlib import Path
from typing import Annotated
from pydantic import Field
from agent_framework import tool

CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "service_catalog.json"

# Harmless, side-effect-free lookup tool -> safe to run without human approval prompts
@tool(approval_mode="never_require")
def get_service_info(
    service_name: Annotated[
        str,
        Field(description="Normalized service slug, e.g., 'checkout-api' or 'identity-sso'."),
    ],
) -> str:
    """Read-only lookup of Project Northstar service owner team, tier, p95 latency SLO (ms), region, and on-call channel."""
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    normalized = service_name.strip().lower()

    if normalized not in catalog:
        return json.dumps({
            "status": "not_found",
            "requested_service": normalized,
            "known_services": sorted(catalog.keys()),
            "read_only": True,
        })

    return json.dumps({
        "status": "ok",
        "service_name": normalized,
        "metadata": catalog[normalized],
        "read_only": True,
    })
