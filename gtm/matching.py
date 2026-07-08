"""Dedupe and merge Prospect records pulled from Salesforce, Apollo, and
LinkedIn into one record per person.

Primary match key is email; records without an email fall back to a
normalized (name, company) key, and the two indices are kept in sync so a
LinkedIn record with no email still merges into an Apollo/Salesforce record
for the same (name, company) that does have one. This is intentionally
simple -- fuzzy name matching (nicknames, typos, maiden names) is a known
gap; mismatches surface as duplicate Prospects rather than silently merging
the wrong two people.
"""
from __future__ import annotations

from typing import Iterable

from gtm.models import Prospect


def _name_company_key(prospect: Prospect) -> str:
    company = (prospect.company or "").strip().lower()
    return f"{prospect.full_name.strip().lower()}|{company}"


def merge_prospects(*groups: Iterable[Prospect]) -> list[Prospect]:
    merged: list[Prospect] = []
    by_email: dict[str, Prospect] = {}
    by_name_company: dict[str, Prospect] = {}

    for group in groups:
        for prospect in group:
            target = None
            if prospect.email:
                target = by_email.get(prospect.email.strip().lower())
            if target is None:
                target = by_name_company.get(_name_company_key(prospect))

            if target is None:
                merged.append(prospect)
                target = prospect
            else:
                target.merge(prospect)

            if target.email:
                by_email[target.email.strip().lower()] = target
            by_name_company[_name_company_key(target)] = target

    return merged
