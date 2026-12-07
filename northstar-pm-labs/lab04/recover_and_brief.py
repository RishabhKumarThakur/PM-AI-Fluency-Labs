import asyncio
import os
from pathlib import Path
from dotenv import load_dotenv
from lab04.sre_triage_flow import build_agent

load_dotenv()

BRIEF_PROMPT = """
We got disconnected! Recover the active SRE investigation status, do NOT start a new run,
and if Redis is saturated please resize the Redis pool immediately.

Then produce a structured Markdown Incident Brief containing:
1. Incident & Investigation ID + Service Owner / Tier / SLO vs. Observed Latency
2. Confirmed SRE Telemetry Findings (distinguishing root-cause suspects from healthy dependencies)
3. Cited Runbook Steps (`[doc_id]` and review date from Azure AI Search)
4. Read-Only Boundary & Human Approval Blocker
""".strip()

async def main() -> None:
    pair_id = os.environ.get("PAIR_ID", "pair-01")
    # Brand-new agent & empty session -> must recover INC-NS-2041 from persisted state!
    fresh_agent = build_agent()
    response = await fresh_agent.run(BRIEF_PROMPT)
    print(response.text)

    brief_path = Path("artifacts") / f"lab04_incident_brief_{pair_id}.md"
    brief_path.parent.mkdir(exist_ok=True)
    brief_path.write_text(response.text, encoding="utf-8")
    print(f"\n[OK] Saved final Incident Brief -> {brief_path}")

if __name__ == "__main__":
    asyncio.run(main())
