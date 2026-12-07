import argparse
import json
import os
from pathlib import Path
from dotenv import load_dotenv
from azure.identity import AzureCliCredential
from azure.search.documents import SearchClient

load_dotenv()

def run_check(client: SearchClient, label: str, query: str, service_filter: str | None = None) -> dict:
    odata_filter = f"service_name eq '{service_filter}'" if service_filter else None
    results = list(client.search(
        search_text=query,
        filter=odata_filter,
        select=["doc_id", "title", "service_name", "approval_required", "last_reviewed"],
        top=3,
    ))
    print(f"\n=== {label} (filter={odata_filter}) ===")
    hits = []
    for r in results:
        score = round(r["@search.score"], 3)
        print(f"  [{r['doc_id']}] ({r['service_name']}) score={score} | {r['title']}")
        hits.append({"doc_id": r["doc_id"], "service_name": r["service_name"], "score": score, "title": r["title"]})
    if not hits:
        print("  (0 matching documents returned)")
    return {"label": label, "query": query, "filter": odata_filter, "hits": hits}

def main() -> None:
    parser = argparse.ArgumentParser(description="Verify keyword, filtered, and negative Search queries.")
    parser.add_argument("--query", help="Optional custom search query to test.")
    parser.add_argument("--service", help="Optional service_name filter (e.g., 'identity-sso').")
    args = parser.parse_args()

    pair_id = os.environ.get("PAIR_ID", "pair-01")
    index_name = os.environ["AZURE_SEARCH_INDEX_NAME"]
    client = SearchClient(os.environ["AZURE_SEARCH_ENDPOINT"], index_name, AzureCliCredential())

    if args.query:
        run_check(client, "Custom PM Query", args.query, args.service)
        return

    summary = [
        run_check(client, "1. Unfiltered timeout query", "timeout latency pool exhaustion"),
        run_check(client, "2. Service-filtered checkout-api query", "504 gateway timeout redis pool", "checkout-api"),
        run_check(client, "3. Out-of-domain negative query", "mainframe DotMatrix ribbon replacement", "checkout-api"),
    ]

    out = Path("artifacts") / f"lab02_search_verification_{pair_id}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"index_name": index_name, "checks": summary}, indent=2), encoding="utf-8")
    print(f"\n[OK] Saved verification report -> {out}")

if __name__ == "__main__":
    main()
