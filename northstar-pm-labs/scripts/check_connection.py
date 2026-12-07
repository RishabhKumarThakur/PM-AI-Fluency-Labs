import os
from dotenv import load_dotenv
from azure.identity import AzureCliCredential
from agent_framework import Agent
from agent_framework.openai import OpenAIChatClient

load_dotenv()

async def _ping() -> None:
    backend = os.environ.get("ACTIVE_LAB_BACKEND", os.environ.get("LAB_MODE", "azure"))
    pair_id = os.environ.get("PAIR_ID", "pair-01")
    model = os.environ.get("AZURE_OPENAI_MODEL", "gpt-5.4-mini")
    endpoint = os.environ["AZURE_OPENAI_ENDPOINT"]

    client = OpenAIChatClient(
        azure_endpoint=endpoint,
        model=model,
        credential=AzureCliCredential(),
    )
    agent = Agent(client=client, instructions="Reply with the exact single word READY.")
    reply = await agent.run("Connectivity check")
    print(f"[OK] Connected to {model} ({backend}) as pair '{pair_id}' -> {reply.text.strip()}")

if __name__ == "__main__":
    import asyncio
    asyncio.run(_ping())
