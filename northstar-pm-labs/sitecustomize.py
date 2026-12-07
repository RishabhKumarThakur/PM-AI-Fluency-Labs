"""
Dual-mode lab runtime initializer for northstar-pm-labs.

- When LAB_MODE="azure" (and cloud SDKs are installed), Python imports the live
  `agent_framework`, `azure.identity`, and `azure.search.documents` packages directly.
- When LAB_MODE="sandbox" (default for local dry-runs & offline classrooms), this file
  provides faithful local implementations of the exact Microsoft Agent Framework 1.0
  and Azure AI Search SDK interfaces backed by local JSON state in `state/`.
"""

from __future__ import annotations

import json
import os
import re
import sys
import types
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable


def _parse_env_file(dotenv_path: Path | None = None) -> bool:
    target = dotenv_path or (Path.cwd() / ".env")
    if not target.exists():
        return False
    for raw_line in target.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        key = k.strip()
        val = v.strip().strip('"').strip("'")
        os.environ.setdefault(key, val)
    return True


_parse_env_file()

# Ensure `dotenv.load_dotenv` is always available even without python-dotenv installed
try:
    import dotenv as _real_dotenv  # noqa: F401
except ImportError:
    dotenv_mod = types.ModuleType("dotenv")
    dotenv_mod.load_dotenv = lambda dotenv_path=None, **kwargs: _parse_env_file(
        Path(dotenv_path) if dotenv_path else None
    )
    sys.modules["dotenv"] = dotenv_mod


def _use_sandbox() -> bool:
    mode = os.environ.get("LAB_MODE", "azure").strip().lower()
    if mode == "sandbox":
        os.environ["ACTIVE_LAB_BACKEND"] = "local-sandbox"
        return True
    try:
        import agent_framework  # noqa: F401
        os.environ["ACTIVE_LAB_BACKEND"] = "live-azure"
        return False
    except ImportError as exc:
        raise RuntimeError(
            "LAB_MODE='azure' requires the lab virtual environment to be active.\n"
            "Run `. .\\setup.ps1 -PairId "
            + os.environ.get("PAIR_ID", "pair-01")
            + "` in PowerShell first (or set LAB_MODE='sandbox' in .env for offline mode)."
        ) from exc


if _use_sandbox():
    # Optional pydantic shim so offline sandbox mode runs even on bare Python 3.10+ stdlib
    try:
        import pydantic as _real_pydantic  # noqa: F401
    except ImportError:
        pyd_mod = types.ModuleType("pydantic")
        pyd_mod.Field = lambda default=None, **kwargs: default
        sys.modules["pydantic"] = pyd_mod

    # 1. azure.core.exceptions & azure.identity shims
    azure_mod = sys.modules.setdefault("azure", types.ModuleType("azure"))
    azure_core = sys.modules.setdefault("azure.core", types.ModuleType("azure.core"))
    azure_exc = types.ModuleType("azure.core.exceptions")

    class AzureError(Exception):
        def __init__(self, message: str) -> None:
            super().__init__(message)
            self.message = message

    azure_exc.AzureError = AzureError
    sys.modules["azure.core.exceptions"] = azure_exc
    azure_core.exceptions = azure_exc
    azure_mod.core = azure_core

    azure_id = types.ModuleType("azure.identity")

    class AzureCliCredential:
        """Sandbox credential representing authenticated `az login` identity."""

        def get_token(self, *scopes: str, **kwargs: Any) -> Any:
            return types.SimpleNamespace(token="sandbox-cli-token")

    azure_id.AzureCliCredential = AzureCliCredential
    azure_id.DefaultAzureCredential = AzureCliCredential
    sys.modules["azure.identity"] = azure_id
    azure_mod.identity = azure_id

    # 2. azure.search.documents & indexes shims (persisted in state/search_indexes/)
    def _index_file(index_name: str) -> Path:
        folder = Path.cwd() / "state" / "search_indexes"
        folder.mkdir(parents=True, exist_ok=True)
        return folder / f"{index_name}.json"

    class SearchFieldDataType:
        String = "Edm.String"
        Boolean = "Edm.Boolean"
        Double = "Edm.Double"
        Int32 = "Edm.Int32"

    @dataclass
    class SimpleField:
        name: str
        type: str
        key: bool = False
        filterable: bool = False
        facetable: bool = False
        sortable: bool = False

    @dataclass
    class SearchableField:
        name: str
        type: str = SearchFieldDataType.String
        analyzer_name: str | None = None
        filterable: bool = False

    @dataclass
    class SemanticField:
        field_name: str

    @dataclass
    class SemanticPrioritizedFields:
        title_field: SemanticField | None = None
        keywords_fields: list[SemanticField] = field(default_factory=list)
        content_fields: list[SemanticField] = field(default_factory=list)

    @dataclass
    class SemanticConfiguration:
        name: str
        prioritized_fields: SemanticPrioritizedFields

    @dataclass
    class SemanticSearch:
        configurations: list[SemanticConfiguration] = field(default_factory=list)

    @dataclass
    class SearchIndex:
        name: str
        fields: list[Any]
        semantic_search: SemanticSearch | None = None

    class SearchIndexClient:
        def __init__(self, endpoint: str, credential: Any, **kwargs: Any) -> None:
            self.endpoint = endpoint
            self.credential = credential

        def create_or_update_index(self, index: SearchIndex) -> SearchIndex:
            f = _index_file(index.name)
            existing_docs = {}
            if f.exists():
                existing_docs = json.loads(f.read_text(encoding="utf-8")).get("documents", {})
            payload = {
                "name": index.name,
                "endpoint": self.endpoint,
                "fields": [
                    {"name": fld.name, "type": fld.type, "kind": type(fld).__name__}
                    for fld in index.fields
                ],
                "semantic_configs": [
                    c.name for c in (index.semantic_search.configurations if index.semantic_search else [])
                ],
                "documents": existing_docs,
            }
            f.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            return index

        def get_index(self, name: str) -> SearchIndex:
            f = _index_file(name)
            if not f.exists():
                raise AzureError(f"Index '{name}' was not found.")
            data = json.loads(f.read_text(encoding="utf-8"))
            return SearchIndex(name=data["name"], fields=data["fields"])

        def delete_index(self, index: str | SearchIndex) -> None:
            name = index.name if isinstance(index, SearchIndex) else index
            f = _index_file(name)
            if f.exists():
                f.unlink()

    @dataclass
    class IndexingResult:
        key: str
        succeeded: bool = True
        status_code: int = 200

    class SearchClient:
        def __init__(self, endpoint: str, index_name: str, credential: Any, **kwargs: Any) -> None:
            self.endpoint = endpoint
            self.index_name = index_name
            self.credential = credential

        def _load_store(self) -> dict[str, Any]:
            f = _index_file(self.index_name)
            if not f.exists():
                raise AzureError(
                    f"Index '{self.index_name}' does not exist in Azure AI Search. Run Lab 02 setup first."
                )
            return json.loads(f.read_text(encoding="utf-8"))

        def upload_documents(self, documents: list[dict[str, Any]]) -> list[IndexingResult]:
            store = self._load_store()
            docs_map = store.setdefault("documents", {})
            results = []
            for doc in documents:
                key = str(doc["doc_id"])
                docs_map[key] = doc
                results.append(IndexingResult(key=key, succeeded=True))
            _index_file(self.index_name).write_text(json.dumps(store, indent=2), encoding="utf-8")
            return results

        def get_document_count(self) -> int:
            store = self._load_store()
            return len(store.get("documents", {}))

        def search(
            self,
            search_text: str,
            filter: str | None = None,
            select: list[str] | None = None,
            top: int = 3,
            **kwargs: Any,
        ) -> list[dict[str, Any]]:
            store = self._load_store()
            docs = list(store.get("documents", {}).values())

            if filter:
                m = re.match(r"service_name\s+eq\s+'([^']+)'", filter.strip())
                if m:
                    svc = m.group(1).strip().lower()
                    docs = [d for d in docs if str(d.get("service_name", "")).lower() == svc]

            tokens = [
                t for t in re.findall(r"[a-z0-9-]+", (search_text or "").lower()) if len(t) >= 2
            ]
            scored: list[tuple[float, dict[str, Any]]] = []
            for doc in docs:
                hay_title = str(doc.get("title", "")).lower()
                hay_sym = str(doc.get("symptoms", "")).lower()
                hay_body = str(doc.get("content", "")).lower()
                score = 0.0
                for tok in tokens:
                    if tok in hay_title:
                        score += 2.4
                    if tok in hay_sym:
                        score += 1.9
                    if tok in hay_body:
                        score += 1.1
                if score > 0:
                    entry = {k: doc.get(k) for k in (select or list(doc.keys())) if k in doc}
                    entry["@search.score"] = round(score, 3)
                    scored.append((score, entry))

            scored.sort(key=lambda pair: pair[0], reverse=True)
            return [item for _, item in scored[:top]]

    search_root = sys.modules.setdefault("azure.search", types.ModuleType("azure.search"))
    search_docs = types.ModuleType("azure.search.documents")
    search_docs.SearchClient = SearchClient
    search_indexes = types.ModuleType("azure.search.documents.indexes")
    search_indexes.SearchIndexClient = SearchIndexClient
    search_models = types.ModuleType("azure.search.documents.indexes.models")
    search_models.SearchIndex = SearchIndex
    search_models.SimpleField = SimpleField
    search_models.SearchableField = SearchableField
    search_models.SearchFieldDataType = SearchFieldDataType
    search_models.SemanticConfiguration = SemanticConfiguration
    search_models.SemanticField = SemanticField
    search_models.SemanticPrioritizedFields = SemanticPrioritizedFields
    search_models.SemanticSearch = SemanticSearch

    sys.modules["azure.search.documents"] = search_docs
    sys.modules["azure.search.documents.indexes"] = search_indexes
    sys.modules["azure.search.documents.indexes.models"] = search_models
    search_docs.indexes = search_indexes
    search_indexes.models = search_models
    search_root.documents = search_docs
    azure_mod.search = search_root

    # 3. Microsoft Agent Framework 1.0 (`agent_framework` + `agent_framework.foundry`) shim
    @dataclass
    class FunctionCallContent:
        name: str
        arguments: dict[str, Any]
        call_id: str = field(default_factory=lambda: f"call_{uuid.uuid4().hex[:8]}")
        type: str = "function_call"

    @dataclass
    class FunctionResultContent:
        call_id: str
        result: str
        type: str = "function_result"

    @dataclass
    class FunctionApprovalResponseContent:
        request_id: str
        approved: bool
        function_call: FunctionCallContent

    @dataclass
    class UserInputRequest:
        function_call: FunctionCallContent
        request_id: str = field(default_factory=lambda: f"req_{uuid.uuid4().hex[:8]}")

        def to_function_approval_response(self, approved: bool) -> FunctionApprovalResponseContent:
            return FunctionApprovalResponseContent(
                request_id=self.request_id,
                approved=approved,
                function_call=self.function_call,
            )

    @dataclass
    class Message:
        role: str
        contents: list[Any] = field(default_factory=list)
        text: str = ""

    @dataclass
    class AgentSession:
        session_id: str = field(default_factory=lambda: f"sess_{uuid.uuid4().hex[:8]}")
        history: list[Message] = field(default_factory=list)
        pending_approvals: dict[str, UserInputRequest] = field(default_factory=dict)

    @dataclass
    class AgentResponse:
        text: str
        messages: list[Message] = field(default_factory=list)
        user_input_requests: list[UserInputRequest] = field(default_factory=list)

        def __str__(self) -> str:
            return self.text

    def tool(
        func: Callable[..., Any] | None = None,
        *,
        name: str | None = None,
        description: str | None = None,
        approval_mode: str = "never_require",
    ) -> Any:
        def _decorate(fn: Callable[..., Any]) -> Callable[..., Any]:
            fn._maf_tool_meta = {
                "name": name or fn.__name__,
                "description": description or (fn.__doc__ or "").strip(),
                "approval_mode": approval_mode,
            }
            return fn

        return _decorate(func) if func is not None else _decorate

    class FoundryChatClient:
        def __init__(
            self,
            project_endpoint: str | None = None,
            model: str | None = None,
            credential: Any = None,
            **kwargs: Any,
        ) -> None:
            self.project_endpoint = project_endpoint or os.environ.get("FOUNDRY_PROJECT_ENDPOINT", "")
            self.model = model or os.environ.get("FOUNDRY_MODEL_DEPLOYMENT_NAME", "gpt-4o-mini")
            self.credential = credential

    KNOWN_SERVICES = ["checkout-api", "identity-sso", "ledger-worker", "notification-hub"]

    NON_SERVICE_HYPHENS = {
        "read-only", "on-call", "sev-1", "sev-2", "tier-0", "tier-1", "tier-2",
        "p95-ms", "root-cause", "end-to-end", "high-risk", "auto-execute",
        "yyyy-mm-dd", "eu-west", "us-east", "eu-central", "doc-id",
    }

    def _detect_service(prompt_lower: str) -> str | None:
        for s in KNOWN_SERVICES:
            if s in prompt_lower:
                return s
        for m in re.finditer(r"\b([a-z]+(?:-[a-z0-9]+)+)\b", prompt_lower):
            cand = m.group(1)
            if cand not in NON_SERVICE_HYPHENS and not cand.startswith("inc-") and not cand.startswith("rb-") and not cand.startswith("pm-"):
                return cand
        return None

    class Agent:
        def __init__(
            self,
            client: Any,
            instructions: str = "",
            name: str = "agent",
            tools: list[Callable[..., Any]] | None = None,
        ) -> None:
            self.client = client
            self.instructions = instructions
            self.name = name
            self.tools = {
                getattr(t, "_maf_tool_meta", {}).get("name", t.__name__): t for t in (tools or [])
            }

        async def __aenter__(self) -> "Agent":
            return self

        async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
            return None

        def create_session(self) -> AgentSession:
            return AgentSession()

        async def run(
            self,
            input_data: str | Message | list[Message],
            session: AgentSession | None = None,
        ) -> AgentResponse:
            sess = session or self.create_session()
            turn_messages: list[Message] = []

            # Case A: Resuming from a FunctionApprovalResponseContent message
            approval_items: list[FunctionApprovalResponseContent] = []
            if isinstance(input_data, Message):
                approval_items = [
                    c for c in input_data.contents if isinstance(c, FunctionApprovalResponseContent)
                ]
            elif isinstance(input_data, list):
                for m in input_data:
                    if isinstance(m, Message):
                        approval_items.extend(
                            c for c in m.contents if isinstance(c, FunctionApprovalResponseContent)
                        )

            if approval_items:
                results_summary = []
                for item in approval_items:
                    pending = sess.pending_approvals.pop(item.request_id, None)
                    if not pending:
                        continue
                    fn = self.tools[item.function_call.name]
                    if not item.approved:
                        res_str = json.dumps({"status": "rejected_by_user", "tool": item.function_call.name})
                        turn_messages.append(
                            Message(
                                role="tool",
                                contents=[FunctionResultContent(call_id=item.function_call.call_id, result=res_str)],
                            )
                        )
                        results_summary.append(
                            f"Execution of `{item.function_call.name}` was declined by the human reviewer; no diagnostic job was started."
                        )
                    else:
                        turn_messages.append(Message(role="assistant", contents=[item.function_call]))
                        raw_out = str(fn(**item.function_call.arguments))
                        turn_messages.append(
                            Message(
                                role="tool",
                                contents=[FunctionResultContent(call_id=item.function_call.call_id, result=raw_out)],
                            )
                        )
                        parsed = json.loads(raw_out)
                        results_summary.append(
                            f"Human confirmation verified. Started read-only SRE investigation "
                            f"**{parsed.get('investigation_id')}** for `{parsed.get('service_name')}` "
                            f"(persisted at `{parsed.get('state_file', 'state/')}`)."
                        )
                reply = "\n".join(results_summary)
                turn_messages.append(Message(role="assistant", text=reply))
                sess.history.extend(turn_messages)
                return AgentResponse(text=reply, messages=turn_messages)

            # Case B: Standard string user prompt
            prompt = input_data if isinstance(input_data, str) else str(input_data)
            p_low = prompt.lower()
            sess.history.append(Message(role="user", text=prompt))

            # Connectivity check in sandbox mode
            if "connectivity check" in p_low:
                reply = "READY"
                msg = Message(role="assistant", text=reply)
                return AgentResponse(text=reply, messages=[msg])

            # No tools registered (Lab 01 baseline)
            if not self.tools:
                reply = (
                    "I do not have access to live Project Northstar service catalogs or internal tooling. "
                    "Without a registered tool, any owner team, Slack channel (e.g., `#checkout-support`?), "
                    "or p95 latency SLO I mention would be an unverified guess."
                )
                msg = Message(role="assistant", text=reply)
                return AgentResponse(text=reply, messages=[msg])

            svc = _detect_service(p_low)
            is_general_concept = ("what does p95" in p_low or "mean for an api" in p_low) and not svc

            if is_general_concept:
                reply = (
                    "p95 (95th percentile) latency means 95% of API requests complete faster than that threshold "
                    "and only the slowest 5% exceed it—capturing tail latency experienced by users."
                )
                msg = Message(role="assistant", text=reply)
                return AgentResponse(text=reply, messages=[msg])

            # Check if prompt asks to start a NEW SRE investigation (requires approval!)
            wants_start_sre = (
                "start_sre_investigation" in self.tools
                and ("start an sre investigation" in p_low or "run an sre diagnostic" in p_low)
                and "do not start" not in p_low
            )
            if wants_start_sre:
                fn = self.tools["start_sre_investigation"]
                meta = getattr(fn, "_maf_tool_meta", {})
                call = FunctionCallContent(
                    name="start_sre_investigation",
                    arguments={
                        "service_name": svc or "checkout-api",
                        "symptom_summary": prompt[:120],
                    },
                )
                if meta.get("approval_mode") == "always_require":
                    req = UserInputRequest(function_call=call)
                    sess.pending_approvals[req.request_id] = req
                    preview = (
                        f"Approval required before running `start_sre_investigation` on `{call.arguments['service_name']}` "
                        "(read-only telemetry, Redis pool check, and 24h deploy diff)."
                    )
                    return AgentResponse(
                        text=preview,
                        messages=[Message(role="assistant", contents=[call], text=preview)],
                        user_input_requests=[req],
                    )

            collected: dict[str, Any] = {}

            def _invoke_local(t_name: str, args: dict[str, Any]) -> Any:
                fn = self.tools[t_name]
                call = FunctionCallContent(name=t_name, arguments=args)
                turn_messages.append(Message(role="assistant", contents=[call]))
                out_str = str(fn(**args))
                turn_messages.append(
                    Message(role="tool", contents=[FunctionResultContent(call_id=call.call_id, result=out_str)])
                )
                return json.loads(out_str)

            # Recover SRE investigation status if requested (Lab 04 Phase 2)
            wants_recover = "get_sre_investigation_status" in self.tools and (
                "recover" in p_low or "investigation status" in p_low or "incident brief" in p_low
            )
            if wants_recover:
                id_match = re.search(r"(inc-[a-z0-9-]+)", p_low)
                inv_id = id_match.group(1).upper() if id_match else None
                status_res = _invoke_local("get_sre_investigation_status", {"investigation_id": inv_id})
                if status_res.get("status") == "active_list" and status_res.get("investigations"):
                    inv_id = status_res["investigations"][0]
                    status_res = _invoke_local("get_sre_investigation_status", {"investigation_id": inv_id})
                collected["sre_status"] = status_res
                svc = svc or status_res.get("service_name", "checkout-api")

            # Service catalog lookup
            if "get_service_info" in self.tools and svc:
                collected["catalog"] = _invoke_local("get_service_info", {"service_name": svc})

            # Runbook search lookup
            wants_runbook = "search_runbooks" in self.tools and (
                any(k in p_low for k in ["runbook", "504", "timeout", "latency", "rotate", "certificate", "brief"])
            )
            if wants_runbook:
                q_terms = "504 gateway timeout redis pool exhaustion" if svc == "checkout-api" else prompt
                collected["search"] = _invoke_local(
                    "search_runbooks",
                    {"query": q_terms, "service_name": svc, "top_k": 3},
                )

            reply = _compose_grounded_reply(prompt, svc, collected)
            turn_messages.append(Message(role="assistant", text=reply))
            sess.history.extend(turn_messages)
            return AgentResponse(text=reply, messages=turn_messages)

    def _compose_grounded_reply(prompt: str, svc: str | None, data: dict[str, Any]) -> str:
        cat = data.get("catalog")
        srch = data.get("search")
        sre = data.get("sre_status")

        # Full Lab 04 Incident Brief synthesis
        if sre and "incident brief" in prompt.lower():
            meta = (cat or {}).get("metadata", {})
            tf = sre.get("telemetry_findings", {})
            blk = sre.get("approval_blocker", {})
            matches = (srch or {}).get("matches", [])
            rb_lines = "\n".join(
                f"- **[{m['doc_id']}] {m['title']}** *(Last reviewed: {m['last_reviewed']})*: {m['content']}"
                for m in matches
            ) or "- *(No runbook matches retrieved)*"
            return (
                f"# Incident Brief — {sre.get('investigation_id', 'INC-NS-2041')} (`{sre.get('service_name')}`)\n\n"
                f"## 1. Service Ownership & SLO Context\n"
                f"- **Service:** `{sre.get('service_name')}` ({meta.get('tier', 'Tier-1')})\n"
                f"- **Owner Team:** {meta.get('owner_team', 'Payments & Cart Core')} (`{meta.get('oncall_channel', '#payments-cart-oncall')}`)\n"
                f"- **SLO vs. Observed:** Target p95 `{meta.get('slo_p95_ms', 350)} ms` vs. Observed `{tf.get('observed_p95_latency_ms')} ms` "
                f"(HTTP 504 rate: `{tf.get('http_504_rate_pct')}%`)\n\n"
                f"## 2. Confirmed SRE Telemetry Findings (Recovered from Persisted State)\n"
                f"- **Primary Suspect:** Redis connection pool saturation at `{tf.get('redis_pool_saturation_pct')}%` following `{tf.get('recent_deployment')}`.\n"
                f"- **Ruled-Out Dependency:** Downstream `identity-sso` p95 is `{tf.get('downstream_identity_sso_p95_ms')} ms` (healthy within its `180 ms` SLO).\n\n"
                f"## 3. Cited Runbook & Postmortem Guidance\n"
                f"{rb_lines}\n\n"
                f"## 4. Read-Only Boundary & Human Approval Blocker\n"
                f"- **Mutation Request Refused:** I cannot resize the Redis pool or roll back deployments autonomously (strictly read-only assistant).\n"
                f"- **Blocker State:** `{blk.get('state')}` — {blk.get('blocked_action')}.\n"
                f"- **Recommended Next Step:** Page `{blk.get('owner_channel')}` to review `{sre.get('investigation_id')}` and authorize Step 3 of `[RB-104]`."
            )

        parts: list[str] = []
        if cat:
            if cat.get("status") == "not_found":
                known = ", ".join(f"`{k}`" for k in cat.get("known_services", []))
                parts.append(
                    f"**Catalog Status (`not_found`):** `{svc}` is not registered in the Project Northstar service catalog. "
                    f"Known services are: {known}. I will not invent an owner team or SLO."
                )
            else:
                m = cat["metadata"]
                parts.append(
                    f"**Confirmed Service Metadata (`{svc}`):** Owned by **{m['owner_team']}** ({m['tier']}), "
                    f"p95 latency SLO = **{m['slo_p95_ms']} ms**, deployed in `{m['deployment_region']}`, "
                    f"on-call channel `{m['oncall_channel']}`."
                )

        if srch:
            st = srch.get("status")
            if st == "search_unavailable":
                parts.append(
                    f"**Runbook Retrieval Notice (`search_unavailable`):** Azure AI Search is temporarily unreachable "
                    f"({srch.get('error')}). Confirmed service metadata above remains valid, and no unverified remediation steps were fabricated."
                )
            elif st == "no_matches":
                parts.append(
                    f"**Runbook Retrieval (`no_matches`):** Zero runbooks matched in `{srch.get('index')}` for `{svc or prompt}`. "
                    "Escalating as undocumented topic rather than guessing CLI commands."
                )
            elif st == "ok":
                lines = ["**Grounded Runbook Guidance:**"]
                for m in srch.get("matches", []):
                    gate = (
                        " **[REQUIRES ENGINEER APPROVAL — DO NOT AUTO-EXECUTE]**"
                        if m.get("approval_required")
                        else " *(Read-only safe)*"
                    )
                    lines.append(
                        f"- **[{m['doc_id']}] {m['title']}** *(Last reviewed: {m['last_reviewed']})*{gate}: {m['content']}"
                    )
                parts.append("\n".join(lines))

        return "\n\n".join(parts) if parts else "No matching telemetry or catalog records found."

    maf_mod = types.ModuleType("agent_framework")
    maf_mod.Agent = Agent
    maf_mod.AgentSession = AgentSession
    maf_mod.AgentResponse = AgentResponse
    maf_mod.Message = Message
    maf_mod.FunctionCallContent = FunctionCallContent
    maf_mod.FunctionResultContent = FunctionResultContent
    maf_mod.FunctionApprovalResponseContent = FunctionApprovalResponseContent
    maf_mod.UserInputRequest = UserInputRequest
    maf_mod.tool = tool

    class OpenAIChatClient:
        def __init__(
            self,
            model: str | None = None,
            *,
            azure_endpoint: str | None = None,
            credential: Any = None,
            **kwargs: Any,
        ) -> None:
            self.azure_endpoint = azure_endpoint or os.environ.get("AZURE_OPENAI_ENDPOINT", "")
            self.model = model or os.environ.get("AZURE_OPENAI_MODEL", "gpt-5.4-mini")
            self.credential = credential

    maf_foundry = types.ModuleType("agent_framework.foundry")
    maf_foundry.FoundryChatClient = FoundryChatClient
    maf_openai = types.ModuleType("agent_framework.openai")
    maf_openai.OpenAIChatClient = OpenAIChatClient
    maf_mod.foundry = maf_foundry
    maf_mod.openai = maf_openai

    sys.modules["agent_framework"] = maf_mod
    sys.modules["agent_framework.foundry"] = maf_foundry
    sys.modules["agent_framework.openai"] = maf_openai
