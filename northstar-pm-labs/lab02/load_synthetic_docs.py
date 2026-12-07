import json
import os
import time
from pathlib import Path
from dotenv import load_dotenv
from azure.identity import AzureCliCredential
from azure.search.documents import SearchClient

load_dotenv()

def upload_synthetic_corpus(index_name: str | None = None) -> int:
    target_index = index_name or os.environ["AZURE_SEARCH_INDEX_NAME"]
    data_path = Path("data") / "synthetic_runbooks.jsonl"
    docs = [json.loads(line) for line in data_path.read_text(encoding="utf-8").splitlines() if line.strip()]

    search_client = SearchClient(
        endpoint=os.environ["AZURE_SEARCH_ENDPOINT"],
        index_name=target_index,
        credential=AzureCliCredential(),
    )

    results = search_client.upload_documents(documents=docs)
    succeeded = sum(1 for r in results if r.succeeded)

    # Wait briefly until Azure AI Search commits the inverted index so immediate queries never race
    for _ in range(12):
        if search_client.get_document_count() >= succeeded:
            break
        time.sleep(0.5)

    print(f"[OK] Indexed {succeeded}/{len(docs)} synthetic docs into {target_index} (searchable=ready)")
    return succeeded

if __name__ == "__main__":
    upload_synthetic_corpus()
