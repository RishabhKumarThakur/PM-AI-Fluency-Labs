import json
import os
from typing import Annotated
from pydantic import Field
from azure.core.exceptions import AzureError
from azure.identity import AzureCliCredential
from azure.search.documents import SearchClient
from agent_framework import tool

@tool(approval_mode="never_require")
def search_runbooks(
    query: Annotated[str, Field(description="Symptom or troubleshooting keywords, e.g., '504 timeout redis pool'.")],
    service_name: Annotated[str | None, Field(description="Optional service slug filter such as 'checkout-api'.")] = None,
    top_k: Annotated[int, Field(description="Maximum documents to retrieve (bounded 1 to 5).")] = 3,
) -> str:
    """Searches the pair's Azure AI Search runbook and postmortem index for cited troubleshooting steps."""
    # Controlled fault-injection toggle for Failure Mode testing in Lab 03 Step 4
    if os.environ.get("SIMULATE_SEARCH_OUTAGE") == "1":
        return json.dumps({
            "status": "search_unavailable",
            "retry_attempts": 2,
            "error": "Simulated transient Search timeout after 2 bounded retries.",
            "instruction": "State that runbook retrieval is temporarily unavailable; do not invent remediation steps.",
        })

    bounded_k = max(1, min(top_k, 5))
    index_name = os.environ["AZURE_SEARCH_INDEX_NAME"]
    safe_svc = service_name.strip().lower().replace("'", "''") if service_name else None
    odata_filter = f"service_name eq '{safe_svc}'" if safe_svc else None

    try:
        client = SearchClient(
            endpoint=os.environ["AZURE_SEARCH_ENDPOINT"],
            index_name=index_name,
            credential=AzureCliCredential(),
        )
        try:
            raw_hits = list(client.search(
                search_text=query,
                filter=odata_filter,
                query_type="semantic",
                semantic_configuration_name="runbook-semantic-config",
                select=["doc_id", "title", "service_name", "doc_type", "last_reviewed", "approval_required", "content"],
                top=bounded_k,
            ))
        except AzureError:
            # Graceful fallback for Free/Basic Search tiers where Semantic Ranker is disabled
            raw_hits = list(client.search(
                search_text=query,
                filter=odata_filter,
                select=["doc_id", "title", "service_name", "doc_type", "last_reviewed", "approval_required", "content"],
                top=bounded_k,
            ))
    except AzureError as exc:
        return json.dumps({
            "status": "search_unavailable",
            "index": index_name,
            "error": str(exc),
        })

    if not raw_hits:
        return json.dumps({
            "status": "no_matches",
            "index": index_name,
            "query": query,
            "filter": odata_filter,
            "matches": [],
        })

    matches = [
        {
            "doc_id": h["doc_id"],
            "title": h["title"],
            "service_name": h["service_name"],
            "doc_type": h["doc_type"],
            "last_reviewed": h["last_reviewed"],
            "approval_required": h["approval_required"],
            "score": round(h["@search.score"], 3),
            "content": h["content"],
        }
        for h in raw_hits
    ]
    return json.dumps({"status": "ok", "index": index_name, "matches": matches})
