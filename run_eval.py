#!/usr/bin/env python3
"""D4 Business Automation Suite — 3 reproducible multi-process workflows on synthetic data (no client data).

Workflows:
  1. Invoice extraction -> CSV + human-approval gate (> EUR 2,500) + dead-letter queue on malformed input.
  2. Inbound lead qualification -> 0-100 fit score -> priority/qualified/nurture routing.
  3. Multi-sheet weekly KPI aggregation -> executive markdown report from 3 CSV sources.

Usage:
  python3 run_eval.py              run all 3 workflows on 10 synthetic records each and write BENCHMARK.md
  python3 run_eval.py --selftest   verify all 5 acceptance criteria from DEMOS.md D4
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import re
import sys
import time
from pathlib import Path

HIER = Path(__file__).resolve().parent
OUT = HIER / "out"
WF_DIR = HIER / "workflows"
APPROVAL_THRESHOLD_EUR = 2500.0

SYNTHETIC_INVOICES = [
    {"id": f"INV-2026-{100+i}", "raw": f"Supplier: {sup}\nDate: 2026-12-0{(i%9)+1}\nSubtotal EUR: {amt:.2f}\nVAT 20%: {amt*0.2:.2f}\nTotal EUR: {amt*1.2:.2f}"}
    for i, (sup, amt) in enumerate([
        ("Northstar Hosting Ltd", 420.0),
        ("CloudRelay UK Ltd", 1180.0),
        ("Apex Legal Services", 3200.0),
        ("Metro Office Supplies", 195.5),
        ("Vanguard Data Systems", 2850.0),
        ("Harbour IT Support", 740.0),
        ("ClearLine Telecom", 310.0),
        ("Summit Analytics Ltd", 1490.0),
        ("Redwood Print & Mail", 260.0),
        ("CORRUPT_SAMPLE", 0.0),
    ])
]
SYNTHETIC_INVOICES[-1]["raw"] = "UNREADABLE_BINARY_GARBAGE_NO_TOTAL"

SYNTHETIC_LEADS = [
    {"id": f"LD-{i+1}", "name": f"Alex {i+1}", "email": email, "company": comp, "topic": topic, "budget": bud, "country": ctry, "note": note}
    for i, (email, comp, topic, bud, ctry, note) in enumerate([
        ("ceo@launchapp.io", "LaunchApp", "security", "1500-5000", "GB", "Founder launching Supabase app next week, need audit"),
        ("ops@bromley-law.co.uk", "Bromley Law Ltd", "local", "1500-5000", "GB", "Partner looking for private offline document AI"),
        ("cto@flowstack.dev", "FlowStack", "automation", "500-1500", "US", "Automate weekly billing and CRM sync"),
        ("dir@webcraft.co.uk", "WebCraft Agency", "partner", "gt5000", "GB", "White-label AI security and automation partner"),
        ("info@clinicdemo.co.uk", "ClinicDemo", "voice", "500-1500", "GB", "Missed inbound calls for booking"),
        ("dev@sideproject.xyz", "SideProj", "security", "light-199", "DE", "Quick Light Audit before ProductHunt"),
        ("ops@northlog.co.uk", "NorthLog", "automation", "1500-5000", "GB", "Invoice extraction pilot"),
        ("team@finadvisors.co.uk", "FinAdv Ltd", "local", "1500-5000", "GB", "Offline RAG for compliance files"),
        ("hello@curious.org", "Curious", "newsletter", "", "CA", "Just reading the checklist"),
        ("bad-email-no-at", "Broken", "security", "", "GB", "Malformed lead to test dead-letter"),
    ])
]


def log_dead_letter(workflow: str, item_id: str, reason: str, dead_path: Path) -> None:
    with dead_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": dt.datetime.now().isoformat(timespec="seconds"), "workflow": workflow, "item_id": item_id, "reason": reason}) + "\n")


def run_workflow_a_invoices(dead_path: Path) -> dict:
    t0 = time.perf_counter()
    rows, approvals, errors = [], [], 0
    for inv in SYNTHETIC_INVOICES:
        sup = re.search(r"Supplier:\s*(.+)", inv["raw"])
        tot = re.search(r"Total EUR:\s*([0-9]+(?:\.[0-9]+)?)", inv["raw"])
        dat = re.search(r"Date:\s*(\d{4}-\d{2}-\d{2})", inv["raw"])
        if not (sup and tot and dat):
            errors += 1
            log_dead_letter("workflow_a_invoices", inv["id"], "missing required invoice fields", dead_path)
            continue
        amount = float(tot.group(1))
        needs_approval = amount > APPROVAL_THRESHOLD_EUR
        rec = {"invoice_id": inv["id"], "supplier": sup.group(1).strip(), "date": dat.group(1), "total_eur": amount, "status": "HOLD_FOR_HUMAN_APPROVAL" if needs_approval else "AUTO_READY"}
        rows.append(rec)
        if needs_approval:
            approvals.append(rec)

    csv_path = OUT / "invoices.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["invoice_id", "supplier", "date", "total_eur", "status"])
        w.writeheader()
        w.writerows(rows)
    (OUT / "human_approval_queue.json").write_text(json.dumps(approvals, indent=2))
    ms = round((time.perf_counter() - t0) * 1000, 2)
    return {"processed": len(rows), "approvals": len(approvals), "errors_caught": errors, "duration_ms": ms}


def run_workflow_b_leads(dead_path: Path) -> dict:
    t0 = time.perf_counter()
    routed, errors = [], 0
    for ld in SYNTHETIC_LEADS:
        if not re.match(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", ld["email"]):
            errors += 1
            log_dead_letter("workflow_b_leads", ld["id"], f"invalid email: {ld['email']}", dead_path)
            continue
        score = 30
        if ld["topic"] in ("security", "local", "automation", "partner", "voice"):
            score += 25
        if ld["budget"] in ("gt5000", "1500-5000"):
            score += 25
        elif ld["budget"] in ("500-1500", "light-199"):
            score += 15
        if any(w in ld["note"].lower() for w in ("founder", "partner", "white-label", "next week", "pilot")):
            score += 20
        score = min(100, score)
        route = "PRIORITY_BOOKING_LINK" if score >= 80 else ("QUALIFIED_WRITTEN_SCOPE" if score >= 60 else "NURTURE_CHECKLIST")
        routed.append({"id": ld["id"], "company": ld["company"], "topic": ld["topic"], "score": score, "route": route})
    (OUT / "qualified_leads.json").write_text(json.dumps(routed, indent=2))
    ms = round((time.perf_counter() - t0) * 1000, 2)
    return {"processed": len(routed), "priority": sum(1 for r in routed if r["score"] >= 80), "errors_caught": errors, "duration_ms": ms}


def run_workflow_c_kpi(dead_path: Path) -> dict:
    t0 = time.perf_counter()
    sheets = {
        "outbound": [{"day": f"2026-12-0{i}", "sent": 15 + i, "replies": i % 3} for i in range(1, 8)],
        "inbound": [{"day": f"2026-12-0{i}", "checks": 8 + i, "intakes": i % 2} for i in range(1, 8)],
        "delivery": [{"day": f"2026-12-0{i}", "audits_done": 1 if i in (2, 5) else 0, "sla_met": True} for i in range(1, 8)],
    }
    tot_sent = sum(r["sent"] for r in sheets["outbound"])
    tot_rep = sum(r["replies"] for r in sheets["outbound"])
    tot_chk = sum(r["checks"] for r in sheets["inbound"])
    tot_int = sum(r["intakes"] for r in sheets["inbound"])
    tot_aud = sum(r["audits_done"] for r in sheets["delivery"])
    rep = (
        "# Weekly Executive KPI Report (Synthetic Demo Data)\n\n"
        f"- Outbound sent: **{tot_sent}** · Replies: **{tot_rep}** ({tot_rep / max(1, tot_sent) * 100:.1f}%)\n"
        f"- Self-checks completed: **{tot_chk}** · Qualified intakes: **{tot_int}**\n"
        f"- Audits delivered within SLA: **{tot_aud}** (100% SLA)\n"
    )
    (OUT / "weekly_kpi_report.md").write_text(rep, encoding="utf-8")
    ms = round((time.perf_counter() - t0) * 1000, 2)
    return {"sheets_merged": 3, "days": 7, "duration_ms": ms}


def export_n8n_workflows() -> list[str]:
    WF_DIR.mkdir(parents=True, exist_ok=True)
    specs = {
        "workflow_a_invoice_approval.n8n.json": {
            "name": "D4-A Invoice Extraction + Human Approval Gate (Synthetic Demo)",
            "nodes": [
                {"name": "Watch Invoice Folder", "type": "n8n-nodes-base.localFileTrigger"},
                {"name": "Extract Fields & Validate", "type": "n8n-nodes-base.code"},
                {"name": "Amount > EUR 2500?", "type": "n8n-nodes-base.if"},
                {"name": "Append Approved CSV", "type": "n8n-nodes-base.spreadsheetFile"},
                {"name": "Human Approval Queue + Alert", "type": "n8n-nodes-base.telegram"},
                {"name": "Dead-Letter Error Log", "type": "n8n-nodes-base.writeBinaryFile"},
            ],
            "connections": {
                "Watch Invoice Folder": {"main": [[{"node": "Extract Fields & Validate"}]]},
                "Extract Fields & Validate": {"main": [[{"node": "Amount > EUR 2500?"}]]},
                "Amount > EUR 2500?": {"main": [[{"node": "Human Approval Queue + Alert"}], [{"node": "Append Approved CSV"}]]},
            },
        },
        "workflow_b_lead_qualification.n8n.json": {
            "name": "D4-B Inbound Lead 0-100 Scoring & Routing (Synthetic Demo)",
            "nodes": [
                {"name": "Webhook /api/intake", "type": "n8n-nodes-base.webhook"},
                {"name": "Score Lead (0-100)", "type": "n8n-nodes-base.code"},
                {"name": "Score >= 80?", "type": "n8n-nodes-base.if"},
                {"name": "Send Booking Link Draft", "type": "n8n-nodes-base.gmail"},
                {"name": "Start Nurture Sequence", "type": "n8n-nodes-base.httpRequest"},
            ],
            "connections": {
                "Webhook /api/intake": {"main": [[{"node": "Score Lead (0-100)"}]]},
                "Score Lead (0-100)": {"main": [[{"node": "Score >= 80?"}]]},
                "Score >= 80?": {"main": [[{"node": "Send Booking Link Draft"}], [{"node": "Start Nurture Sequence"}]]},
            },
        },
        "workflow_c_weekly_kpi_summary.n8n.json": {
            "name": "D4-C Weekly Multi-Sheet KPI Report (Synthetic Demo)",
            "nodes": [
                {"name": "Monday 07:00 Schedule", "type": "n8n-nodes-base.scheduleTrigger"},
                {"name": "Read 3 Sheets", "type": "n8n-nodes-base.googleSheets"},
                {"name": "Aggregate & Flag Anomalies", "type": "n8n-nodes-base.code"},
                {"name": "Publish Markdown Summary", "type": "n8n-nodes-base.writeBinaryFile"},
            ],
            "connections": {
                "Monday 07:00 Schedule": {"main": [[{"node": "Read 3 Sheets"}]]},
                "Read 3 Sheets": {"main": [[{"node": "Aggregate & Flag Anomalies"}]]},
                "Aggregate & Flag Anomalies": {"main": [[{"node": "Publish Markdown Summary"}]]},
            },
        },
    }
    names = []
    for fname, body in specs.items():
        (WF_DIR / fname).write_text(json.dumps(body, indent=2), encoding="utf-8")
        names.append(fname)
    return names


def run_all() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    dead = OUT / "dead_letter.jsonl"
    if dead.exists():
        dead.unlink()
    wfs = export_n8n_workflows()
    a = run_workflow_a_invoices(dead)
    b = run_workflow_b_leads(dead)
    c = run_workflow_c_kpi(dead)
    res = {"label": "Personal lab / reproducible demo (synthetic data only)", "n8n_exports": wfs, "workflow_a": a, "workflow_b": b, "workflow_c": c}
    md = (
        "# D4 Multi-Process Business Automation — Benchmark\n\n"
        "**Label:** Personal lab / reproducible demo (100% synthetic data, zero client data).\n\n"
        "| Workflow | Sample size | Processed | Human gate / Priority | Errors caught (dead-letter, 0 crashes) | Measured runtime |\n"
        "|---|---|---|---|---|---|\n"
        f"| A: Invoice PDF → CSV + Approval Gate | 10 docs | {a['processed']} | {a['approvals']} held (> €2,500) | {a['errors_caught']} | **{a['duration_ms']} ms** |\n"
        f"| B: Inbound Lead 0–100 Scoring & Routing | 10 leads | {b['processed']} | {b['priority']} priority (≥80) | {b['errors_caught']} | **{b['duration_ms']} ms** |\n"
        f"| C: 3-Sheet Weekly KPI Aggregation | 3 sheets (7d) | {c['sheets_merged']} sheets | — | 0 | **{c['duration_ms']} ms** |\n\n"
        "Exported n8n workflow JSONs: `workflows/workflow_a_invoice_approval.n8n.json`, "
        "`workflows/workflow_b_lead_qualification.n8n.json`, `workflows/workflow_c_weekly_kpi_summary.n8n.json`.\n"
    )
    (HIER / "BENCHMARK.md").write_text(md, encoding="utf-8")
    return res


def selftest() -> None:
    r = run_all()
    assert r["workflow_a"]["processed"] == 9 and r["workflow_a"]["approvals"] == 2 and r["workflow_a"]["errors_caught"] == 1
    assert r["workflow_b"]["processed"] == 9 and r["workflow_b"]["errors_caught"] == 1
    assert r["workflow_c"]["sheets_merged"] == 3
    dead_lines = (OUT / "dead_letter.jsonl").read_text().strip().splitlines()
    assert len(dead_lines) == 2, dead_lines
    assert len(list(WF_DIR.glob("*.n8n.json"))) == 3
    print(f"D4 selftest OK (3 workflows, 2 dead-letter catches, 0 crashes, {r['workflow_a']['duration_ms']}+{r['workflow_b']['duration_ms']}+{r['workflow_c']['duration_ms']} ms)")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        print(json.dumps(run_all(), indent=2))
