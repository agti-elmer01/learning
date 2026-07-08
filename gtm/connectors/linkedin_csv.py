"""LinkedIn connector -- CSV-based, not live API/scraping.

LinkedIn has no public API for exporting Sales Navigator search results or
automating connection data, and scraping LinkedIn violates its Terms of
Service. The compliant path is LinkedIn's own export tools:

  * Connections:      https://www.linkedin.com/mypreferences/d/download-my-data
                       -> "Connections.csv"
  * Sales Navigator:   export a saved search or lead list to CSV from the
                       Sales Navigator UI (Lists -> ... -> Export).

This module parses both export formats into Prospect records. Column names
vary slightly by export vintage, so lookups are case-insensitive and
tolerant of a couple of common header variants.
"""
from __future__ import annotations

import csv
from pathlib import Path

from gtm.models import Prospect, SourceSystem

_COLUMN_ALIASES = {
    "first_name": ["First Name", "First name"],
    "last_name": ["Last Name", "Last name"],
    "full_name": ["Full Name", "Name"],
    "company": ["Company", "Current Company", "Company Name"],
    "title": ["Position", "Title", "Current Position"],
    "email": ["Email Address", "Email"],
    "linkedin_url": ["URL", "Profile URL", "Linkedin Url", "LinkedIn URL"],
}


def _find_column(fieldnames: list[str], aliases: list[str]) -> str | None:
    lower_map = {f.lower(): f for f in fieldnames}
    for alias in aliases:
        if alias.lower() in lower_map:
            return lower_map[alias.lower()]
    return None


def load_csv(path: str | Path) -> list[Prospect]:
    path = Path(path)
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        columns = {key: _find_column(fieldnames, aliases) for key, aliases in _COLUMN_ALIASES.items()}

        prospects = []
        for row in reader:
            full_name = _get(row, columns["full_name"])
            if not full_name:
                first = _get(row, columns["first_name"]) or ""
                last = _get(row, columns["last_name"]) or ""
                full_name = f"{first} {last}".strip()
            if not full_name:
                continue

            prospects.append(
                Prospect(
                    full_name=full_name,
                    company=_get(row, columns["company"]),
                    title=_get(row, columns["title"]),
                    email=_get(row, columns["email"]),
                    linkedin_url=_get(row, columns["linkedin_url"]),
                    sources={SourceSystem.LINKEDIN},
                )
            )
        return prospects


def _get(row: dict[str, str], column: str | None) -> str | None:
    if not column:
        return None
    value = row.get(column, "").strip()
    return value or None
