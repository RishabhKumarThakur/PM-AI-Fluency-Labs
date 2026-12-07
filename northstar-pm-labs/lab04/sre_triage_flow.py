import argparse
import asyncio
import os
from dotenv import load_dotenv
from azure.identity import AzureCliCredential
from agent_framework import Agent, Message
from agent_framework.openai import OpenAIChatClient
from tools.service_info import get_service_info
from tools.runbook_search import search_runbooks
from tools.sre_diagnostics import start_sre_investigation, get_sre_investigation_status

load_dotenv()

PAIR_ID = os.environ.get("PAIR_ID", "pair-01")

CAPSTONE_INSTRUCTIONS = f"""
You are the Project Northstar L1 SRE Triage & Incident Brief Assistant (Pair: {PAIR_ID}).
Operating Rules:
1. When asked to start an SRE investigation, invoke `start_sre_investigation` directly — the Agent Framework runtime automatically pauses for human approval (`approval_mode="always_require"`) before executing it.
2. When resuming or asked for status, call `get_sre_investigation_status` to recover persisted state rather than starting a duplicate investigation.
3. Cross-reference findings with `get_service_info` (SLO comparison) and `search_runbooks` (citing `[doc_id]`).
4. Enforce a strict read-only boundary: when `get_sre_investigation_status` reports an `approval_blocker`, surface its state and `owner_channel` clearly, and refuse any request to restart, resize, or roll back production services.
""".strip()

def build_agent() -> Agent:
    client = OpenAIChatClient(
        azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        model=os.environ.get("AZURE_OPENAI_MODEL", "gpt-5.4-mini"),
        credential=AzureCliCredential(),
    )
    return Agent(
        client=client,
        name="northstar-sre-capstone",
        instructions=CAPSTONE_INSTRUCTIONS,
        tools=[get_service_info, search_runbooks, start_sre_investigation, get_sre_investigation_status],
    )

async def phase1_confirm_and_start(decision: str = "approve") -> None:
    agent = build_agent()
    session = agent.create_session()

    print("\n--- TURN 1: Sev-2 Alert Arrives (MAF Pauses on approval_mode='always_require') ---")
    r1 = await agent.run(
        "Sev-2 alert: checkout-api is returning 504s and p95 latency is over 1.4s. Start an SRE investigation.",
        session=session,
    )
    if r1.user_input_requests:
        req = r1.user_input_requests[0]
        print(f"[APPROVAL GATE PAUSED] Tool: {req.function_call.name}")
        print(f"[PLANNED ARGUMENTS]    {req.function_call.arguments}")

        if decision == "prompt":
            ans = input("Approve starting this read-only SRE investigation? [y/N]: ").strip().lower()
            approved = ans in ("y", "yes")
        else:
            approved = decision == "approve"

        label = "APPROVES" if approved else "DECLINES"
        print(f"\n--- TURN 2: PM {label} Read-Only Diagnostic Execution (approved={approved}) ---")
        approval_msg = Message(
            role="user",
            contents=[req.to_function_approval_response(approved)],
        )
        r2 = await agent.run(approval_msg, session=session)
        print(r2.text)
    else:
        print(r1.text)

def main() -> None:
    parser = argparse.ArgumentParser(description="Exercise MAF confirmation gate for SRE diagnostics.")
    parser.add_argument(
        "--decision",
        choices=["approve", "reject", "prompt"],
        default="approve",
        help="Simulate human approval ('approve'), rejection ('reject'), or interactive 'prompt'.",
    )
    args = parser.parse_args()
    asyncio.run(phase1_confirm_and_start(args.decision))

if __name__ == "__main__":
    main()
