"""Exports the scored, message-drafted prospect list for human review before
anything is pushed to a sequence."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from gtm.intent import classify
from gtm.models import Prospect


def _row(p: Prospect) -> dict:
    angle_summaries = " | ".join(f"{a.label}: {a.hook}" for a in p.messaging_angles)
    return {
        "name": p.full_name,
        "title": p.title or "",
        "company": p.company or "",
        "email": p.email or "",
        "phone": p.phone or "",
        "linkedin_url": p.linkedin_url or "",
        "intent_score": p.intent_score,
        "intent_tier": classify(p.intent_score),
        "intent_signals": "; ".join(s.label for s in p.intent_signals),
        "messaging_angles": angle_summaries,
        "sources": ", ".join(sorted(s.value for s in p.sources)),
    }


def export_csv(prospects: list[Prospect], path: str | Path) -> None:
    rows = [_row(p) for p in prospects]
    if not rows:
        Path(path).write_text("", encoding="utf-8")
        return
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def export_json(prospects: list[Prospect], path: str | Path) -> None:
    payload = []
    for p in prospects:
        row = _row(p)
        row["angles"] = [
            {"label": a.label, "hook": a.hook, "body": a.body, "cta": a.cta}
            for a in p.messaging_angles
        ]
        payload.append(row)
    Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")
