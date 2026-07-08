"""Apollo.io connector: prospecting search, org/people enrichment (emails +
phones), intent topics, and sequence enrollment.

Requires APOLLO_API_KEY in the environment (see .env.example). Uses Apollo's
REST API directly (https://apolloio.github.io/apollo-api-docs/) so this module
has no Apollo-specific SDK dependency beyond `requests`.
"""
from __future__ import annotations

from typing import Any, Iterable

import requests

from gtm.config import ApolloConfig
from gtm.models import IntentSignal, Prospect, SourceSystem


class ApolloConnector:
    def __init__(self, config: ApolloConfig):
        if not config.is_configured:
            raise ValueError(
                "Apollo is not configured. Set APOLLO_API_KEY in your environment."
            )
        self._config = config
        self._session = requests.Session()
        self._session.headers.update({
            "Content-Type": "application/json",
            "X-Api-Key": config.api_key,
        })

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        resp = self._session.post(f"{self._config.base_url}{path}", json=payload, timeout=30)
        resp.raise_for_status()
        return resp.json()

    def search_people(
        self,
        titles: Iterable[str] | None = None,
        industries: Iterable[str] | None = None,
        employee_ranges: Iterable[str] | None = None,
        locations: Iterable[str] | None = None,
        intent_topics: Iterable[str] | None = None,
        per_page: int = 50,
        page: int = 1,
    ) -> list[Prospect]:
        """Prospect search against Apollo's B2B database. Does not return
        emails/phones directly -- call `enrich` on the results for that."""
        payload: dict[str, Any] = {"per_page": per_page, "page": page}
        if titles:
            payload["person_titles"] = list(titles)
        if industries:
            payload["q_organization_keyword_tags"] = list(industries)
        if employee_ranges:
            payload["organization_num_employees_ranges"] = list(employee_ranges)
        if locations:
            payload["person_locations"] = list(locations)
        if intent_topics:
            payload["q_intent_strengths"] = list(intent_topics)

        data = self._post("/mixed_people/search", payload)
        return [self._to_prospect(p) for p in data.get("people", [])]

    def enrich(self, prospects: Iterable[Prospect], reveal_phone: bool = False) -> None:
        """Enrich prospects in place with verified emails (and optionally
        phone numbers) via Apollo's bulk match endpoint. Mutates each
        Prospect's email/phone fields when a match is found."""
        prospects = list(prospects)
        details = []
        for p in prospects:
            entry: dict[str, Any] = {"name": p.full_name}
            if p.company:
                entry["organization_name"] = p.company
            if p.linkedin_url:
                entry["linkedin_url"] = p.linkedin_url
            if p.apollo_person_id:
                entry["id"] = p.apollo_person_id
            details.append(entry)

        data = self._post(
            "/people/bulk_match",
            {
                "details": details,
                "reveal_personal_emails": False,
                "reveal_phone_number": reveal_phone,
            },
        )
        matches = data.get("matches", [])
        for prospect, match in zip(prospects, matches):
            if not match:
                continue
            prospect.email = prospect.email or match.get("email")
            phone_numbers = match.get("phone_numbers") or []
            if phone_numbers and not prospect.phone:
                prospect.phone = phone_numbers[0].get("sanitized_number")
            prospect.apollo_person_id = prospect.apollo_person_id or match.get("id")
            prospect.sources.add(SourceSystem.APOLLO)

            for topic in match.get("intent_signals", []) or []:
                prospect.intent_signals.append(
                    IntentSignal(
                        label=topic.get("topic", "intent"),
                        weight=float(topic.get("score", 0.5)),
                        detail=topic.get("description", ""),
                        source=SourceSystem.APOLLO,
                    )
                )
            if match.get("employment_history"):
                latest = match["employment_history"][0]
                if latest.get("current") and latest.get("start_date"):
                    prospect.recent_job_change = _is_recent(latest["start_date"])

    def search_sequences(self, name_contains: str | None = None) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {}
        if name_contains:
            payload["q_name"] = name_contains
        data = self._post("/emailer_campaigns/search", payload)
        return data.get("emailer_campaigns", [])

    def add_to_sequence(
        self,
        sequence_id: str,
        contact_ids: list[str],
        sender_email_account_id: str,
    ) -> dict[str, Any]:
        """Enroll already-created Apollo contacts into a sequence. This sends
        real outreach -- callers must have explicit user confirmation before
        invoking this."""
        return self._post(
            f"/emailer_campaigns/{sequence_id}/add_contact_ids",
            {
                "contact_ids": contact_ids,
                "emailer_campaign_id": sequence_id,
                "send_email_from_email_account_id": sender_email_account_id,
            },
        )

    def create_contact(self, prospect: Prospect) -> str:
        """Create an Apollo contact record from a Prospect so it can be added
        to a sequence. Returns the new Apollo contact id."""
        first, _, last = prospect.full_name.partition(" ")
        data = self._post(
            "/contacts",
            {
                "first_name": first,
                "last_name": last or None,
                "email": prospect.email,
                "title": prospect.title,
                "organization_name": prospect.company,
            },
        )
        contact_id = data["contact"]["id"]
        prospect.apollo_person_id = prospect.apollo_person_id or contact_id
        return contact_id

    def _to_prospect(self, person: dict[str, Any]) -> Prospect:
        org = person.get("organization") or {}
        return Prospect(
            full_name=person.get("name") or f"{person.get('first_name', '')} {person.get('last_name', '')}".strip(),
            company=org.get("name"),
            title=person.get("title"),
            linkedin_url=person.get("linkedin_url"),
            apollo_person_id=person.get("id"),
            apollo_organization_id=org.get("id"),
            seniority=person.get("seniority"),
            industry=org.get("industry"),
            company_size=org.get("estimated_num_employees"),
            sources={SourceSystem.APOLLO},
        )


def _is_recent(start_date: str, within_days: int = 90) -> bool:
    from datetime import datetime, timezone

    try:
        dt = datetime.fromisoformat(start_date).replace(tzinfo=timezone.utc)
    except ValueError:
        return False
    return (datetime.now(timezone.utc) - dt).days <= within_days
