# D4 Multi-Process Business Automation — Benchmark

**Label:** Personal lab / reproducible demo (100% synthetic data, zero client data).

| Workflow | Sample size | Processed | Human gate / Priority | Errors caught (dead-letter, 0 crashes) | Measured runtime |
|---|---|---|---|---|---|
| A: Invoice PDF → CSV + Approval Gate | 10 docs | 9 | 2 held (> €2,500) | 1 | **0.69 ms** |
| B: Inbound Lead 0–100 Scoring & Routing | 10 leads | 9 | 5 priority (≥80) | 1 | **0.35 ms** |
| C: 3-Sheet Weekly KPI Aggregation | 3 sheets (7d) | 3 sheets | — | 0 | **0.13 ms** |

Exported n8n workflow JSONs: `workflows/workflow_a_invoice_approval.n8n.json`, `workflows/workflow_b_lead_qualification.n8n.json`, `workflows/workflow_c_weekly_kpi_summary.n8n.json`.
