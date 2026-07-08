from gtm.connectors.linkedin_csv import load_csv
from gtm.models import SourceSystem


def test_parses_standard_connections_export(tmp_path):
    csv_path = tmp_path / "Connections.csv"
    csv_path.write_text(
        "First Name,Last Name,Company,Position,Email Address,URL\n"
        "Ada,Lovelace,Acme Corp,CTO,ada@acme.com,https://linkedin.com/in/ada\n",
        encoding="utf-8",
    )

    prospects = load_csv(csv_path)

    assert len(prospects) == 1
    p = prospects[0]
    assert p.full_name == "Ada Lovelace"
    assert p.company == "Acme Corp"
    assert p.title == "CTO"
    assert p.email == "ada@acme.com"
    assert p.sources == {SourceSystem.LINKEDIN}


def test_handles_sales_navigator_export_column_variants(tmp_path):
    csv_path = tmp_path / "SalesNav.csv"
    csv_path.write_text(
        "Full Name,Current Company,Current Position,Profile URL\n"
        "Grace Hopper,Naval Reserve,Rear Admiral,https://linkedin.com/in/grace\n",
        encoding="utf-8",
    )

    prospects = load_csv(csv_path)

    assert len(prospects) == 1
    assert prospects[0].full_name == "Grace Hopper"
    assert prospects[0].email is None


def test_skips_rows_without_a_name(tmp_path):
    csv_path = tmp_path / "Empty.csv"
    csv_path.write_text("First Name,Last Name,Company\n,,Acme\n", encoding="utf-8")

    assert load_csv(csv_path) == []
