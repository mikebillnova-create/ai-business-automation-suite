# D4 — Multi-Process Business Automation Suite (Personal Lab Demo)

**Label:** Reproducible personal lab demonstration using 100% synthetic data (no real client data).

## What is included
1. **Workflow A — Invoice Extraction + Human Approval Gate:** parses 10 synthetic invoices to CSV, routes invoices > EUR 2,500 to `out/human_approval_queue.json`, and catches corrupt input into `out/dead_letter.jsonl` (0 crashes).
2. **Workflow B — Inbound Lead 0–100 Qualification:** scores 10 synthetic leads, routes priority/qualified/nurture, and catches malformed email addresses in `out/dead_letter.jsonl`.
3. **Workflow C — Weekly 3-Sheet KPI Aggregation:** merges 3 operational sheets into `out/weekly_kpi_report.md`.
4. **n8n exports:** `workflows/*.n8n.json` (3 importable workflow definitions).

## Run & verify (< 5 seconds)
```bash
python3 run_eval.py --selftest
```
See `BENCHMARK.md` for measured runtimes and outputs.
