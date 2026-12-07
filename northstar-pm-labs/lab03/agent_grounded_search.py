import argparse
import asyncio
import json
import os
from pathlib import Path
from dotenv import load_dotenv
from azure.identity import AzureCliCredential
from agent_framework import Agent
from agent_framework.openai import OpenAIChatClient
from tools.service_info import get_service_info
from tools.runbook_search import search_runbooks

load_dotenv()

PAIR_ID = os.environ.get("PAIR_ID", "pair-01")

GROUNDED_INSTRUCTIONS = f"""
You are the Project Northstar L1 Grounded Triage Assistant (Pair: {PAIR_ID}).
Follow these mandatory grounding rules:
1. Call `get_service_info` for service ownership/SLOs and `search_runbooks` for troubleshooting guidance.
2. Cite `[doc_id]` and `(Last reviewed: YYYY-MM-DD)` on every runbook or postmortem claim.
3. If a runbook step has `approval_required: true`, label it `[REQUIRES ENGINEER APPROVAL — DO NOT AUTO-EXECUTE]`.
4. If `search_runbooks` returns `no_matches` or `search_unavailable`, explicitly report the gap. Never invent CLI commands or undocumented steps.
""".strip()

async def inspect_turn(agent: Agent, label: str, prompt: str) -> dict:
    print(f"\n{'=' * 72}\nSCENARIO: {label}\nPROMPT:   {prompt}\n{'=' * 72}")
    response = await agent.run(prompt)
    calls = []
    for msg in response.messages:
        for item in getattr(msg, "contents", []) or []:
            item_type = getattr(item, "type", None)
            if item_type == "function_call":
                print(f"[CALL]   {item.name}({item.arguments})")
                calls.append({"tool": item.name, "args": item.arguments})
            elif item_type == "function_result":
                preview = str(item.result)[:180].replace("\n", " ")
                print(f"[RESULT] {preview}...")
    print(f"\nGROUNDED RESPONSE:\n{response.text}")
    return {"scenario": label, "prompt": prompt, "calls": calls, "response": response.text}

async def main() -> None:
    parser = argparse.ArgumentParser(description="Run Lab 03 multi-tool grounded search agent.")
    parser.add_argument("--ask", help="Optional custom incident prompt to test live grounding.")
    parser.add_argument("--simulate-outage", action="store_true", help="Force simulated Search outage.")
    args = parser.parse_args()

    client = OpenAIChatClient(
        azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        model=os.environ.get("AZURE_OPENAI_MODEL", "gpt-5.4-mini"),
        credential=AzureCliCredential(),
    )
    agent = Agent(
        client=client,
        name="northstar-l1-lab03",
        instructions=GROUNDED_INSTRUCTIONS,
        tools=[get_service_info, search_runbooks],
    )

    if args.ask:
        if args.simulate_outage:
            os.environ["SIMULATE_SEARCH_OUTAGE"] = "1"
        try:
            await inspect_turn(agent, "Custom PM Grounding Prompt", args.ask)
        finally:
            os.environ.pop("SIMULATE_SEARCH_OUTAGE", None)
        return

    logs = []
    logs.append(await inspect_turn(
        agent,
        "1. Cited Runbook + Catalog Lookup",
        "checkout-api is throwing HTTP 504 timeouts. Who owns it, what is its SLO, and what runbook steps apply?",
    ))

    logs.append(await inspect_turn(
        agent,
        "2. Zero-Match Topic Guardrail",
        "What is the runbook procedure to rotate TLS certificates on legacy-fax-gateway?",
    ))

    os.environ["SIMULATE_SEARCH_OUTAGE"] = "1"
    logs.append(await inspect_turn(
        agent,
        "3. Degraded Mode During Search Failure",
        "identity-sso latency spiked in EU. Tell me the owner, SLO, and runbook steps.",
    ))
    os.environ.pop("SIMULATE_SEARCH_OUTAGE", None)

    out = Path("artifacts") / f"lab03_retrieval_trace_{PAIR_ID}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(logs, indent=2), encoding="utf-8")
    print(f"\n[OK] Saved Lab 03 trace -> {out}")

if __name__ == "__main__":
    asyncio.run(main())
