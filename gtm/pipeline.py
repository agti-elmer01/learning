"""Orchestrates the full run: search Salesforce + Apollo (+ optional LinkedIn
CSV exports) -> dedupe/merge -> enrich missing emails/phones -> score buying
intent -> draft 3 messaging angles -> export a reviewable list -> optionally
push qualified prospects into an Apollo sequence.

Nothing gets sent to a real person until `push=True` is passed explicitly,
separate from everything upstream, which only ever reads data.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from gtm.config import Settings
from gtm.connectors.apollo import ApolloConnector
from gtm.connectors.linkedin_csv import load_csv as load_linkedin_csv
from gtm.connectors.salesforce import SalesforceConnector
from gtm.enrichment import enrich_missing_contact_info
from gtm.intent import classify, score_all
from gtm.matching import merge_prospects
from gtm.messaging import SenderContext, draft_angles_for_all
from gtm.models import Prospect
from gtm.sequencer import PushResult, push_to_sequence


@dataclass
class ICPFilter:
    titles: list[str] = field(default_factory=list)
    industries: list[str] = field(default_factory=list)
    employee_ranges: list[str] = field(default_factory=list)
    locations: list[str] = field(default_factory=list)


@dataclass
class RunResult:
    prospects: list[Prospect]
    push_result: PushResult | None = None


def run(
    settings: Settings,
    icp: ICPFilter,
    sender: SenderContext,
    linkedin_csv_paths: list[str | Path] | None = None,
    min_intent_score_for_drafting: float = 0.0,
    sequence_id: str | None = None,
    sender_email_account_id: str | None = None,
    push: bool = False,
    reveal_phone: bool = False,
) -> RunResult:
    groups: list[list[Prospect]] = []

    if settings.salesforce.is_configured:
        sf = SalesforceConnector(settings.salesforce)
        groups.append(sf.search_contacts(titles=icp.titles, industries=icp.industries))

    apollo = ApolloConnector(settings.apollo) if settings.apollo.is_configured else None
    if apollo:
        groups.append(
            apollo.search_people(
                titles=icp.titles,
                industries=icp.industries,
                employee_ranges=icp.employee_ranges,
                locations=icp.locations,
            )
        )

    for csv_path in linkedin_csv_paths or []:
        groups.append(load_linkedin_csv(csv_path))

    prospects = merge_prospects(*groups)

    if apollo:
        enrich_missing_contact_info(prospects, apollo, reveal_phone=reveal_phone)

    score_all(prospects)
    prospects.sort(key=lambda p: p.intent_score, reverse=True)

    to_draft = [p for p in prospects if p.intent_score >= min_intent_score_for_drafting]
    if to_draft and settings.anthropic.is_configured:
        draft_angles_for_all(to_draft, sender, settings.anthropic)

    push_result = None
    if sequence_id and sender_email_account_id and apollo:
        qualified = [p for p in to_draft if classify(p.intent_score) in ("hot", "warm")]
        push_result = push_to_sequence(
            qualified,
            apollo,
            sequence_id=sequence_id,
            sender_email_account_id=sender_email_account_id,
            dry_run=not push,
        )

    return RunResult(prospects=prospects, push_result=push_result)
