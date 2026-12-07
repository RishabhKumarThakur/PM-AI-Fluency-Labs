import argparse
import os
from dotenv import load_dotenv
from azure.core.exceptions import AzureError
from azure.identity import AzureCliCredential
from azure.search.documents import SearchClient
from lab02.create_pair_index import create_runbook_index
from lab02.load_synthetic_docs import upload_synthetic_corpus

load_dotenv()

def main() -> None:
    parser = argparse.ArgumentParser(description="Verify or restore Lab 02 pair index checkpoint.")
    parser.add_argument("--index", default=os.environ.get("AZURE_SEARCH_INDEX_NAME", "idx-pair-01-runbooks"))
    args = parser.parse_args()

    os.environ["AZURE_SEARCH_INDEX_NAME"] = args.index
    endpoint = os.environ["AZURE_SEARCH_ENDPOINT"]
    client = SearchClient(endpoint=endpoint, index_name=args.index, credential=AzureCliCredential())

    try:
        count = client.get_document_count()
        if count < 8:
            raise AzureError(f"Expected 8 docs, found {count}")
    except AzureError:
        print(f"[CHECKPOINT] Restoring missing or incomplete index '{args.index}'...")
        create_runbook_index(args.index)
        upload_synthetic_corpus(args.index)
        count = client.get_document_count()

    print(f"[READY] Index '{args.index}' verified with {count} documents.")

if __name__ == "__main__":
    main()
