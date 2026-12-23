---
title: PM AI Fluency Academy V2
description: Four connected missions on agentic delivery, ADLC 2.0, agent advancements, and tokenomics for Program Managers
author: RishabhKumarThakur
ms.date: 2026-12-23
ms.topic: tutorial
keywords:
  - agentic delivery
  - adlc 2.0
  - agent advancements
  - tokenomics
  - program manager labs
estimated_reading_time: 3
---

## Overview

Version 2 is a self-contained learning simulation for Program Managers. Four progressive 60-minute missions take *Project Northstar* from an ambiguous request to an evidence-based investment decision. Version 1 (the hands-on Azure labs in the repository root) is unchanged.

* Live page: <https://rishabhkumarthakur.github.io/PM-AI-Fluency-Labs/v2/>
* Version 1 portal: <https://rishabhkumarthakur.github.io/PM-AI-Fluency-Labs/>

| Mission | Topic              | Outcome                                                                     | Handoff artifact                |
|---------|--------------------|-----------------------------------------------------------------------------|---------------------------------|
| 1       | Agentic delivery   | Source-backed plan with bounded delegation and named human accountability   | `northstar_delivery_brief`      |
| 2       | ADLC 2.0           | Lifecycle gates, test cases, and an explicit release decision               | `northstar_lifecycle_scorecard` |
| 3       | Agent advancements | Simplest capable agent design with explicit permitted actions               | `northstar_agent_design`        |
| 4       | Tokenomics         | Unit-economics comparison and a defensible decision                         | `northstar_investment_brief`    |

## Run it

Open [`index.html`](index.html) in any browser. No build step, server, Azure resource, or credentials are required.

```powershell
git clone https://github.com/RishabhKumarThakur/PM-AI-Fluency-Labs.git
cd PM-AI-Fluency-Labs
start .\v2\index.html
```

## Notes

* Progress is saved only in your browser (`localStorage` key `northstar-pm-academy-v2`) and does not affect Version 1 progress.
* Stories, traces, and prices are illustrative. Passing a mission is not a production-readiness assessment.
* The page opens in light theme by default. Use the theme button, or add `?scoutTheme=dark` to the URL.
