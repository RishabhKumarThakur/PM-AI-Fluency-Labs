import argparse
import os
from dotenv import load_dotenv
from azure.identity import AzureCliCredential
from azure.search.documents.indexes import SearchIndexClient

load_dotenv()

def main() -> None:
    parser = argparse.ArgumentParser(description="Delete only your pair-specific Azure AI Search index.")
    parser.add_argument("--index", default=os.environ.get("AZURE_SEARCH_INDEX_NAME", "idx-pair-01-runbooks"))
    args = parser.parse_args()

    index_client = SearchIndexClient(
        endpoint=os.environ["AZURE_SEARCH_ENDPOINT"],
        credential=AzureCliCredential(),
    )
    index_client.delete_index(args.index)
    print(f"[CLEANUP OK] Deleted pair index '{args.index}'.")

if __name__ == "__main__":
    main()
