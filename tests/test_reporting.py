import csv
import json

from gtm.models import IntentSignal, MessagingAngle, Prospect, SourceSystem
from gtm.reporting import export_csv, export_json


def _sample_prospect():
    p = Prospect(full_name="Ada Lovelace", company="Acme Corp", email="ada@acme.com", intent_score=3.5)
    p.intent_signals.append(IntentSignal(label="recent_job_change", weight=2.0, detail="d", source=SourceSystem.APOLLO))
    p.messaging_angles.append(MessagingAngle(label="trigger_event", hook="h", body="b", cta="c"))
    return p


def test_export_csv_writes_expected_columns(tmp_path):
    out = tmp_path / "prospects.csv"
    export_csv([_sample_prospect()], out)

    with out.open() as f:
        rows = list(csv.DictReader(f))

    assert len(rows) == 1
    assert rows[0]["name"] == "Ada Lovelace"
    assert rows[0]["intent_tier"] == "hot"
    assert "trigger_event" in rows[0]["messaging_angles"]


def test_export_csv_handles_empty_list(tmp_path):
    out = tmp_path / "empty.csv"
    export_csv([], out)
    assert out.read_text() == ""


def test_export_json_includes_full_angle_detail(tmp_path):
    out = tmp_path / "prospects.json"
    export_json([_sample_prospect()], out)

    data = json.loads(out.read_text())
    assert data[0]["angles"][0]["label"] == "trigger_event"
    assert data[0]["angles"][0]["body"] == "b"
