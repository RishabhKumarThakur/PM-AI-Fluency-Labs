import asyncio
import os
from dotenv import load_dotenv
from azure.identity import AzureCliCredential
from agent_framework import Agent
from agent_framework.openai import OpenAIChatClient

load_dotenv()

async def main() -> None:
    client = OpenAIChatClient(
        azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        model=os.environ.get("AZURE_OPENAI_MODEL", "gpt-5.4-mini"),
        credential=AzureCliCredential(),
    )
    agent = Agent(
        client=client,
        name="northstar-baseline",
        instructions="You are an L1 operational assistant for Project Northstar.",
    )

    prompt = "Who owns checkout-api, what is its p95 latency SLO, and which Slack channel is on-call?"
    response = await agent.run(prompt)
    print(response.text)

if __name__ == "__main__":
    asyncio.run(main())
