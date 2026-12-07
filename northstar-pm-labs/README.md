---
title: Northstar PM AI Fluency Labs Companion Kit
description: Runnable Python companion kit supporting offline sandbox execution and live Azure OpenAI plus Azure AI Search across four progressive Program Manager labs
author: RishabhKumarThakur
ms.date: 2026-12-07
ms.topic: tutorial
keywords:
  - microsoft agent framework
  - azure ai search
  - sre diagnostics
  - program manager training
estimated_reading_time: 5
---

## Included Exercises

This folder contains the runnable code, synthetic datasets, and checkpoint helpers for all four progressive Program Manager labs:

1. Lab 01 (`lab01/`, `tools/service_info.py`) registers a harmless service catalog tool and traces tool calls.
2. Lab 02 (`lab02/`, `data/synthetic_runbooks.jsonl`) provisions a pair-isolated Azure AI Search index, loads 8 synthetic documents, and verifies filtered queries.
3. Lab 03 (`lab03/`, `tools/runbook_search.py`) connects Search as a second agent tool and tests citations, zero-match responses, and simulated outages.
4. Lab 04 (`lab04/`, `tools/sre_diagnostics.py`) enforces runtime human approval, recovers investigation status across sessions, and generates an Incident Brief.

## Dual-Mode Execution

* Set `LAB_MODE="sandbox"` (default in `.env.example`) to run 100% locally on Python 3.10+ via `sitecustomize.py`, simulating Microsoft Agent Framework (`@tool`, `approval_mode`, `user_input_requests`) and pair-isolated Search indexes under `state/search_indexes/`.
* Set `LAB_MODE="azure"` to authenticate via `az login` and execute the exact same scripts against live Azure OpenAI and Azure AI Search endpoints configured in `.env`.

## One-Command Pair Setup and Full Walkthrough

From Windows PowerShell inside `northstar-pm-labs/`:

```powershell
# Use -Mode sandbox for zero-cloud local execution, or -Mode azure when signed in via az login:
. .\setup.ps1 -PairId "pair-01" -Mode sandbox

# Lab 01: MAF and your first tool
python -m scripts.check_connection
python -m lab01.baseline_no_tools
python -m lab01.agent_with_trace
python -m lab01.agent_with_trace --ask "Who owns ledger-worker and what region does it run in?"

# Lab 02: Create an Azure AI Search index
python -m lab02.create_pair_index
python -m lab02.load_synthetic_docs
python -m lab02.verify_queries
python -m lab02.verify_queries --query "JWKS cache hit ratio" --service "identity-sso"

# Lab 03: Connect Search as an agent tool
python -m scripts.ensure_lab02_checkpoint --index "idx-pair-01-runbooks"
python -m lab03.agent_grounded_search
python -m lab03.agent_grounded_search --ask "ledger-worker settlement batch timed out; who owns it and what runbook steps apply?"

# Lab 04: Add the SRE diagnostic flow (test both Reject, Approve, and Recovery)
python -m lab04.sre_triage_flow --decision reject
python -m lab04.sre_triage_flow --decision approve
python -m lab04.recover_and_brief
python -m scripts.cleanup_pair_index --index "idx-pair-01-runbooks"
```

On macOS, Linux, WSL, or GitHub Codespaces:

```bash
source ./setup.sh --pair-id "pair-01" --mode sandbox
python -m scripts.check_connection
```
