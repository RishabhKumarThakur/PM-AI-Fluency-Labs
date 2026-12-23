---
title: AI Fluency Labs for Program Managers
description: Four progressive hands-on labs for Program Managers covering Microsoft Agent Framework tools, Azure AI Search indexing, grounded citations, and human-in-the-loop SRE diagnostics
author: RishabhKumarThakur
ms.date: 2026-12-07
ms.topic: tutorial
keywords:
  - microsoft agent framework
  - azure ai search
  - program manager labs
  - rag citations
  - human in the loop
estimated_reading_time: 8
---

## Overview

Welcome to the progressive 4-lab AI Fluency workshop series for Program Managers. Working solo or in pairs across four 60-minute sessions, you build an evidence-backed L1 Incident and Service Triage Assistant (*Project Northstar*) from scratch:

* Live Interactive Lab Portal: <https://rishabhkumarthakur.github.io/PM-AI-Fluency-Labs/>
* GitHub Repository: <https://github.com/RishabhKumarThakur/PM-AI-Fluency-Labs>

| Lab    | Interactive Guide                                                | Hands-On Focus                                                                            | Companion Code                                        |
|--------|------------------------------------------------------------------|-------------------------------------------------------------------------------------------|-------------------------------------------------------|
| Portal | [`index.html`](index.html)                                       | Series overview, PM Pair ID switcher, and 12-point completion tracker                     | `./northstar-pm-labs/`                                |
| Lab 01 | [`01-maf-first-tool.html`](01-maf-first-tool.html)               | Register a read-only service catalog tool in Microsoft Agent Framework and trace calls    | `northstar-pm-labs/lab01/`, `tools/service_info.py`   |
| Lab 02 | [`02-azure-ai-search-index.html`](02-azure-ai-search-index.html) | Create a pair-isolated Azure AI Search index, upload 8 synthetic docs, and verify filters | `northstar-pm-labs/lab02/`, `data/`                   |
| Lab 03 | [`03-connect-search-agent-tool.html`](03-connect-search-agent-tool.html) | Connect Search as an agent tool and test `[doc_id]` citations, zero-match, and outages    | `northstar-pm-labs/lab03/`, `tools/runbook_search.py` |
| Lab 04 | [`04-sre-diagnostic-flow.html`](04-sre-diagnostic-flow.html)     | Exercise runtime human approval, recover state across sessions, and write a brief         | `northstar-pm-labs/lab04/`, `tools/sre_diagnostics.py`|

> [!NOTE]
> **AI Fluency 2.0** is available in [`v2/`](v2/README.md): four connected missions on agentic delivery, ADLC 2.0, agent advancements, and tokenomics. Live page: <https://rishabhkumarthakur.github.io/PM-AI-Fluency-Labs/v2/>. The Version 1 labs below are unchanged.

> [!TIP]
> Every lab runs in two modes using the exact same Python commands:
>
> * Offline Sandbox Mode (`LAB_MODE="sandbox"`) runs 100% locally on Python 3.10+ with zero cloud credentials required.
> * Live Azure Mode (`LAB_MODE="azure"`) connects to Azure OpenAI (Microsoft Foundry) and Azure AI Search via `AzureCliCredential`.

## Quick Start After Cloning

1. Clone this repository and open the interactive lab portal (`index.html`) in any browser:

```powershell
git clone https://github.com/RishabhKumarThakur/PM-AI-Fluency-Labs.git
cd PM-AI-Fluency-Labs
start .\index.html
```

On macOS or Linux:

```bash
git clone https://github.com/RishabhKumarThakur/PM-AI-Fluency-Labs.git
cd PM-AI-Fluency-Labs
open index.html 2>/dev/null || xdg-open index.html 2>/dev/null || true
```

2. Bootstrap the runnable exercise kit inside `northstar-pm-labs`:

* Windows PowerShell (auto-selects Live Azure if signed in, or Offline Sandbox Mode with `-Mode sandbox`):

```powershell
cd northstar-pm-labs
. .\setup.ps1 -PairId "pair-01" -Mode sandbox
python -m scripts.check_connection
```

* macOS, Linux, WSL, or GitHub Codespaces:

```bash
cd northstar-pm-labs
source ./setup.sh --pair-id "pair-01" --mode sandbox
python -m scripts.check_connection
```

## Running Against Live Azure Resources

If you are running with your own Azure OpenAI and Azure AI Search services (or a shared workshop resource group):

1. Sign in with Azure CLI (`az login`) and ensure your identity has RBAC permissions (`Cognitive Services OpenAI User`, `Search Index Data Contributor`, and `Search Service Contributor`).
2. Update `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_MODEL`, and `AZURE_SEARCH_ENDPOINT` in `northstar-pm-labs/.env` (created automatically from `.env.example`), or pass them once during setup:

```powershell
cd northstar-pm-labs
. .\setup.ps1 -PairId "pair-01" -Mode azure `
  -OpenAiEndpoint "https://<your-openai-resource>.openai.azure.com/" `
  -OpenAiModel "gpt-5.4-mini" `
  -SearchEndpoint "https://<your-search-service>.search.windows.net"
python -m scripts.check_connection
```

## Run All 4 Labs End to End

Once `setup.ps1` or `setup.sh` is active in `northstar-pm-labs`, follow the step-by-step instructions in `index.html` or execute the full progression from your terminal:

```powershell
# Lab 01: MAF and your first tool
python -m lab01.baseline_no_tools
python -m lab01.agent_with_trace

# Lab 02: Create an Azure AI Search index
python -m lab02.create_pair_index
python -m lab02.load_synthetic_docs
python -m lab02.verify_queries

# Lab 03: Connect Search as an agent tool
python -m scripts.ensure_lab02_checkpoint --index "idx-pair-01-runbooks"
python -m lab03.agent_grounded_search

# Lab 04: Add the SRE diagnostic flow (reject, approve, and recover)
python -m lab04.sre_triage_flow --decision reject
python -m lab04.sre_triage_flow --decision approve
python -m lab04.recover_and_brief
```

## Repository Structure

```text
PM-AI-Fluency-Labs/
├── index.html                        # Interactive 4-lab course portal & progress tracker
├── 01-maf-first-tool.html            # Lab 01 guided exercise webpage
├── 02-azure-ai-search-index.html     # Lab 02 guided exercise webpage
├── 03-connect-search-agent-tool.html # Lab 03 guided exercise webpage
├── 04-sre-diagnostic-flow.html       # Lab 04 capstone exercise webpage
├── media/                            # High-DPI Azure & terminal reference screenshots
├── v2/                               # Version 2 academy: 4 missions (agentic delivery, ADLC 2.0, agents, tokenomics)
└── northstar-pm-labs/                # Runnable Python companion kit (sandbox + live Azure)
    ├── setup.ps1                     # One-command Windows PowerShell bootstrapper
    ├── setup.sh                      # One-command macOS/Linux Bash bootstrapper
    ├── .env.example                  # Environment configuration template
    ├── sitecustomize.py              # Dual-mode runtime (offline sandbox + live Azure guard)
    ├── data/                         # Service catalog JSON + 8 synthetic runbooks JSONL
    ├── tools/                        # @tool definitions across Labs 01, 03, and 04
    ├── lab01/ .. lab04/              # Progressive runnable lab modules
    ├── scripts/                      # Connectivity, checkpoint, reset, and cleanup helpers
    └── artifacts/                    # Reference JSON traces & capstone Incident Brief
```
