import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated
from pydantic import Field
from agent_framework import tool

def _state_path() -> Path:
    pair_id = os.environ.get("PAIR_ID", "pair-01")
    path = Path("state") / f"sre_jobs_{pair_id}.json"
    path.parent.mkdir(exist_ok=True)
    return path

def _load_jobs() -> dict:
    p = _state_path()
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

def _save_jobs(jobs: dict) -> None:
    _state_path().write_text(json.dumps(jobs, indent=2), encoding="utf-8")

# MAF first-class human-in-the-loop gate: pauses execution and emits a UserInputRequest!
@tool(approval_mode="always_require")
def start_sre_investigation(
    service_name: Annotated[str, Field(description="Target service slug, e.g., 'checkout-api'.")],
    symptom_summary: Annotated[str, Field(description="Observed alert or symptom description.")],
) -> str:
    """Starts a simulated read-only SRE diagnostic investigation for a Northstar service and returns an investigation_id."""
    svc = service_name.strip().lower()
    inv_id = "INC-NS-2041"
    jobs = _load_jobs()
    jobs[inv_id] = {
        "investigation_id": inv_id,
        "service_name": svc,
        "symptom_summary": symptom_summary,
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "poll_count": 0,
        "status": "running",
        "read_only": True,
        "state_file": str(_state_path()),
    }
    _save_jobs(jobs)
    return json.dumps({
        "status": "started",
        "investigation_id": inv_id,
        "service_name": svc,
        "read_only": True,
        "state_file": str(_state_path()),
    })

@tool(approval_mode="never_require")
def get_sre_investigation_status(
    investigation_id: Annotated[
        str | None,
        Field(description="Investigation ID such as 'INC-NS-2041', or None to list saved investigations."),
    ] = None,
) -> str:
    """Recovers or polls the persisted status and telemetry findings of an SRE investigation."""
    jobs = _load_jobs()
    if not jobs:
        return json.dumps({"status": "no_active_investigations"})

    if not investigation_id:
        return json.dumps({"status": "active_list", "investigations": list(jobs.keys())})

    job = jobs.get(investigation_id.strip().upper())
    if not job:
        return json.dumps({"status": "not_found", "requested_id": investigation_id, "known_ids": list(jobs.keys())})

    job["poll_count"] += 1
    job["status"] = "awaiting_engineer_approval"
    job["telemetry_findings"] = {
        "observed_p95_latency_ms": 1480,
        "http_504_rate_pct": 11.4,
        "redis_pool_saturation_pct": 98.2,
        "recent_deployment": "build-2026.11.4 (deployed 42m ago; lowered idle pool timeout)",
        "downstream_identity_sso_p95_ms": 165,
    }
    job["approval_blocker"] = {
        "state": "AWAITING_ONCALL_ENGINEER_APPROVAL",
        "blocked_action": "Resize Redis maxclients pool or roll back build-2026.11.4",
        "owner_channel": "#payments-cart-oncall",
        "note": "Assistant is strictly read-only; human on-call engineer must approve and execute remediation.",
    }
    _save_jobs(jobs)
    return json.dumps(job)
