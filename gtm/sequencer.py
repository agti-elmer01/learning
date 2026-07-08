"""Pushes qualified prospects into an Apollo outreach sequence.

Apollo sequence steps are templates shared across every enrolled contact --
the API doesn't support rewriting a step's copy per-contact. So this module
does two things:
  1. Ensures each prospect exists as an Apollo contact (creating one if
     needed) and enrolls them in the target sequence.
  2. Leaves the 3 drafted angles as reference material (see
     `reporting.export_prospect_list`) for the rep to hand-pick/paste into
     the sequence step, or into a 1:1 follow-up -- it does not silently
     invent per-contact sequence copy.

This is the one module in the pipeline that sends real outreach. Every
entrypoint here defaults to `dry_run=True` and requires the caller to pass
`dry_run=False` explicitly, after showing the user a confirmation summary,
to actually enroll anyone.
"""
from __future__ import annotations

from dataclasses import dataclass

from gtm.connectors.apollo import ApolloConnector
from gtm.models import Prospect


@dataclass
class PushResult:
    sequence_id: str
    would_enroll: list[str]
    enrolled: list[str]
    skipped_no_email: list[str]
    dry_run: bool


def push_to_sequence(
    prospects: list[Prospect],
    apollo: ApolloConnector,
    sequence_id: str,
    sender_email_account_id: str,
    dry_run: bool = True,
) -> PushResult:
    eligible = [p for p in prospects if p.email]
    skipped = [p.full_name for p in prospects if not p.email]

    if dry_run:
        return PushResult(
            sequence_id=sequence_id,
            would_enroll=[p.full_name for p in eligible],
            enrolled=[],
            skipped_no_email=skipped,
            dry_run=True,
        )

    contact_ids = []
    for p in eligible:
        contact_ids.append(p.apollo_person_id or apollo.create_contact(p))

    if contact_ids:
        apollo.add_to_sequence(
            sequence_id=sequence_id,
            contact_ids=contact_ids,
            sender_email_account_id=sender_email_account_id,
        )

    return PushResult(
        sequence_id=sequence_id,
        would_enroll=[],
        enrolled=[p.full_name for p in eligible],
        skipped_no_email=skipped,
        dry_run=False,
    )
