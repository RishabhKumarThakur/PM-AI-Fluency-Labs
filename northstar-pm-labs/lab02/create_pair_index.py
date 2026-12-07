import os
from dotenv import load_dotenv
from azure.core.exceptions import AzureError
from azure.identity import AzureCliCredential
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SimpleField,
    SearchableField,
    SearchFieldDataType,
    SemanticConfiguration,
    SemanticField,
    SemanticPrioritizedFields,
    SemanticSearch,
)

load_dotenv()

def create_runbook_index(index_name: str | None = None) -> str:
    endpoint = os.environ["AZURE_SEARCH_ENDPOINT"]
    target_name = index_name or os.environ["AZURE_SEARCH_INDEX_NAME"]
    index_client = SearchIndexClient(endpoint=endpoint, credential=AzureCliCredential())

    fields = [
        SimpleField(name="doc_id", type=SearchFieldDataType.String, key=True, filterable=True),
        SearchableField(name="title", type=SearchFieldDataType.String, analyzer_name="en.microsoft"),
        SimpleField(name="service_name", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SimpleField(name="doc_type", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SimpleField(name="last_reviewed", type=SearchFieldDataType.String, sortable=True),
        SimpleField(name="approval_required", type=SearchFieldDataType.Boolean, filterable=True),
        SearchableField(name="symptoms", type=SearchFieldDataType.String, analyzer_name="en.microsoft"),
        SearchableField(name="content", type=SearchFieldDataType.String, analyzer_name="en.microsoft"),
    ]

    semantic_config = SemanticConfiguration(
        name="runbook-semantic-config",
        prioritized_fields=SemanticPrioritizedFields(
            title_field=SemanticField(field_name="title"),
            keywords_fields=[SemanticField(field_name="symptoms")],
            content_fields=[SemanticField(field_name="content")],
        ),
    )

    try:
        index = SearchIndex(
            name=target_name,
            fields=fields,
            semantic_search=SemanticSearch(configurations=[semantic_config]),
        )
        created = index_client.create_or_update_index(index)
    except AzureError:
        # Fallback for Free-tier Search services without Semantic Ranker
        created = index_client.create_or_update_index(SearchIndex(name=target_name, fields=fields))

    print(f"[OK] Created or updated pair index: {created.name} ({len(created.fields)} fields)")
    return created.name

if __name__ == "__main__":
    create_runbook_index()
