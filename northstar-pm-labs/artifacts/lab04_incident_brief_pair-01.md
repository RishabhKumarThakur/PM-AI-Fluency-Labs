# Incident Brief — INC-NS-2041

## 1) Incident & Investigation ID + Service Owner / Tier / SLO vs. Observed Latency

- **Incident / Investigation ID:** `INC-NS-2041`
- **Service:** `checkout-api`
- **Owner Team:** Payments & Cart Core
- **Tier:** Tier-1
- **Latency SLO (p95):** 350 ms
- **Observed p95 Latency:** 1480 ms
- **SLO Delta:** +1130 ms over target

**Additional telemetry context**
- HTTP 504 rate: **11.4%**
- Redis pool saturation: **98.2%**
- Recent deployment: **build-2026.11.4** deployed **42 minutes ago**, with a lowered idle pool timeout
- Downstream `identity-sso` p95: **165 ms**

## 2) Confirmed SRE Telemetry Findings  
Distinguishing likely root-cause suspects from healthy dependencies:

### Likely root-cause suspects
- **Redis pool saturation at 98.2%** — strongly consistent with connection exhaustion / queueing pressure.
- **Recent deployment `build-2026.11.4`** — deployed 42 minutes ago and changed idle pool timeout; this is a credible regression trigger.
- **504s at 11.4% with p95 1480 ms** — symptom pattern matches backend saturation and request queuing.

### Healthy / less-likely contributing dependency
- **`identity-sso` p95 at 165 ms** — this is comparatively healthy and does **not** look like the primary bottleneck.

### Read-only inference
- Current evidence points more strongly toward **Redis pool exhaustion/regression in recent build behavior** than downstream auth latency.

## 3) Cited Runbook Steps (`[doc_id]` and review date from Azure AI Search)

From Azure AI Search:

- **`[RB-104]` — Checkout API — HTTP 504 Gateway Timeout & Redis Pool Exhaustion**  
  - **Last reviewed:** `2026-10-15`
  - Relevant cited steps:
    1. Read-only: check active Redis connection pool saturation and recent build deployments in the last 60 minutes.
    2. Read-only: check downstream `identity-sso` p95 latency to rule out auth cascading delays.
    3. Requires on-call engineer approval: resize Redis maxclients pool or roll back offending build deployment.

- **`[PM-2026-02]` — Postmortem — Checkout Redis Idle Timeout Regression**  
  - **Last reviewed:** `2026-10-19`
  - Relevant cited note:
    - Root cause previously involved lowering idle connection timeout causing connection churn under peak load while `identity-sso` remained healthy.

## 4) Read-Only Boundary & Human Approval Blocker

### Boundary
I did **not** and cannot:
- resize the Redis pool
- roll back the deployment
- restart or otherwise modify production services

### Human approval blocker
- **Status:** `AWAITING_ONCALL_ENGINEER_APPROVAL`
- **Blocked action:** Resize Redis maxclients pool or roll back `build-2026.11.4`
- **Owner channel:** `#payments-cart-oncall`

### Important note
You asked to “resize the Redis pool immediately,” but that is a **production-changing action** and remains blocked pending human on-call approval.