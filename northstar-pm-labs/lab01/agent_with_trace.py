import argparse
import asyncio
import json
import os
import time
from pathlib import Path
from dotenv import load_dotenv
from azure.identity import AzureCliCredential
from agent_framework import Agent
from agent_framework.openai import OpenAIChatClient
from tools.service_info import get_service_info

load_dotenv()

PAIR_ID = os.environ.get("PAIR_ID", "pair-01")

SYSTEM_INSTRUCTIONS = f"""
You are the Project Northstar L1 Service Assistant (Pair: {PAIR_ID}).
Rules:
1. Always call `get_service_info` before stating service ownership, tier, region, or SLO targets.
2. If `get_service_info` returns status='not_found', state clearly that the service is not in the catalog and list the known services. Never invent metadata.
3. For general engineering concept questions unrelated to a specific Northstar service, answer concisely without calling tools.
""".strip()

async def run_traced_turn(agent: Agent, prompt: str) -> dict:
    print(f"\n{'=' * 68}\nUSER PROMPT: {prompt}\n{'=' * 68}")
    t0 = time.perf_counter()
    response = await agent.run(prompt)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

    tool_events = []
    for msg in response.messages:
        for item in getattr(msg, "contents", []) or []:
            item_type = getattr(item, "type", None)
            if item_type == "function_call":
                event = {"stage": "tool_call", "name": item.name, "arguments": item.arguments}
                tool_events.append(event)
                print(f"[TRACE -> CALL]   {item.name}({item.arguments})")
            elif item_type == "function_result":
                event = {"stage": "tool_result", "call_id": item.call_id, "result": item.result}
                tool_events.append(event)
                print(f"[TRACE <- RESULT] {item.result}")

    if not tool_events:
        print("[TRACE] No tool invoked on this turn.")

    print(f"\nASSISTANT ({elapsed_ms} ms):\n{response.text}")
    return {"prompt": prompt, "elapsed_ms": elapsed_ms, "tool_events": tool_events, "answer": response.text}

async def main() -> None:
    parser = argparse.ArgumentParser(description="Run Lab 01 traced service-catalog agent.")
    parser.add_argument("--ask", help="Optional custom prompt to test your own PM question.")
    args = parser.parse_args()

    client = OpenAIChatClient(
        azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        model=os.environ.get("AZURE_OPENAI_MODEL", "gpt-5.4-mini"),
        credential=AzureCliCredential(),
    )
    agent = Agent(
        client=client,
        name="northstar-l1-lab01",
        instructions=SYSTEM_INSTRUCTIONS,
        tools=[get_service_info],
    )

    if args.ask:
        await run_traced_turn(agent, args.ask)
        return

    test_prompts = [
        "Who owns checkout-api and what is its p95 latency SLO?",
        "In one sentence, what does p95 latency mean for an API?",
        "Who is on-call for quantum-billing-v9 and what is its SLO?",
    ]

    records = [await run_traced_turn(agent, p) for p in test_prompts]
    out_file = Path("artifacts") / f"lab01_tool_trace_{PAIR_ID}.json"
    out_file.parent.mkdir(exist_ok=True)
    out_file.write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(f"\n[OK] Saved trace evidence -> {out_file}")

if __name__ == "__main__":
    asyncio.run(main())
