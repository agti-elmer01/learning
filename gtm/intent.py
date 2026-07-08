"""Buying-mode / intent scoring.

Explainable, additive scoring rather than a black-box model: each signal that
fires adds a fixed weight and a human-readable reason to the prospect, so a
rep can see *why* someone was flagged instead of trusting an opaque number.

Signals combined:
  - Apollo intent topics (surging research/content consumption on relevant
    topics), added during ApolloConnector.enrich()
  - Recent job change into the target role (new hires re-evaluate vendors)
  - Recent Salesforce engagement (activity logged in the last N days)
  - Explicit LinkedIn/Sales Navigator "recently changed jobs" flag if present
    in the CSV export (handled the same as recent_job_change)
"""
from __future__ import annotations

from gtm.models import IntentSignal, Prospect, SourceSystem

JOB_CHANGE_WEIGHT = 2.0
RECENT_ACTIVITY_WEIGHT = 1.5
RECENT_ACTIVITY_WINDOW_DAYS = 14

HOT_THRESHOLD = 3.0
WARM_THRESHOLD = 1.5


def score_prospect(prospect: Prospect) -> float:
    """Compute and set `prospect.intent_score`, appending any newly-derived
    signals (Apollo intent topics are expected to already be present from
    enrichment). Returns the score."""
    derived: list[IntentSignal] = []

    if prospect.recent_job_change:
        derived.append(
            IntentSignal(
                label="recent_job_change",
                weight=JOB_CHANGE_WEIGHT,
                detail="Started current role recently -- new leaders commonly re-evaluate vendors in the first 90 days.",
                source=SourceSystem.APOLLO,
            )
        )

    if (
        prospect.days_since_last_crm_activity is not None
        and prospect.days_since_last_crm_activity <= RECENT_ACTIVITY_WINDOW_DAYS
    ):
        derived.append(
            IntentSignal(
                label="recent_crm_activity",
                weight=RECENT_ACTIVITY_WEIGHT,
                detail=f"Salesforce activity logged {prospect.days_since_last_crm_activity}d ago.",
                source=SourceSystem.SALESFORCE,
            )
        )

    # Avoid double-adding derived signals if this function runs twice.
    existing_labels = {s.label for s in prospect.intent_signals}
    for signal in derived:
        if signal.label not in existing_labels:
            prospect.intent_signals.append(signal)

    prospect.intent_score = round(sum(s.weight for s in prospect.intent_signals), 2)
    return prospect.intent_score


def classify(score: float) -> str:
    if score >= HOT_THRESHOLD:
        return "hot"
    if score >= WARM_THRESHOLD:
        return "warm"
    return "cold"


def score_all(prospects: list[Prospect]) -> list[Prospect]:
    for p in prospects:
        score_prospect(p)
    return prospects


def rank(prospects: list[Prospect]) -> list[Prospect]:
    return sorted(prospects, key=lambda p: p.intent_score, reverse=True)
