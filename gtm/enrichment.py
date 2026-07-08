"""Enrichment orchestration: fills in missing emails/phones for merged
prospects via Apollo, in batches, so pipeline callers don't touch the Apollo
connector's HTTP details directly."""
from __future__ import annotations

from gtm.connectors.apollo import ApolloConnector
from gtm.models import Prospect

BATCH_SIZE = 10  # Apollo's bulk_match endpoint caps at 10 people per request


def enrich_missing_contact_info(
    prospects: list[Prospect],
    apollo: ApolloConnector,
    reveal_phone: bool = False,
) -> list[Prospect]:
    needs_enrichment = [p for p in prospects if not p.email or (reveal_phone and not p.phone)]
    for i in range(0, len(needs_enrichment), BATCH_SIZE):
        batch = needs_enrichment[i : i + BATCH_SIZE]
        apollo.enrich(batch, reveal_phone=reveal_phone)
    return prospects
