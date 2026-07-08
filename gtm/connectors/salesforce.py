"""Salesforce connector. Reads Contacts/Leads matching an ICP filter and their
recent activity, for both list-building and engagement-recency intent signals.

Requires the `simple-salesforce` package and SF_USERNAME / SF_PASSWORD /
SF_SECURITY_TOKEN / SF_DOMAIN env vars (see .env.example).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterable

from gtm.config import SalesforceConfig
from gtm.models import Prospect, SourceSystem

CONTACT_FIELDS = (
    "Id", "Name", "Title", "Email", "Phone", "MobilePhone",
    "Account.Name", "Account.Id", "Account.Industry", "Account.NumberOfEmployees",
    "LastActivityDate",
)


class SalesforceConnector:
    def __init__(self, config: SalesforceConfig):
        if not config.is_configured:
            raise ValueError(
                "Salesforce is not configured. Set SF_USERNAME, SF_PASSWORD, "
                "SF_SECURITY_TOKEN (and optionally SF_DOMAIN) in your environment."
            )
        self._config = config
        self._client = self._connect()

    def _connect(self):
        from simple_salesforce import Salesforce  # lazy import: optional dependency

        return Salesforce(
            username=self._config.username,
            password=self._config.password,
            security_token=self._config.security_token,
            domain=self._config.domain,
        )

    def search_contacts(
        self,
        titles: Iterable[str] | None = None,
        industries: Iterable[str] | None = None,
        limit: int = 200,
    ) -> list[Prospect]:
        """SOQL search for Contacts matching a loose ICP filter. Titles/industries
        are matched with LIKE so partial matches (e.g. "VP" matching "VP of Sales")
        still hit."""
        conditions = ["Email != null"]
        if titles:
            title_clauses = " OR ".join(f"Title LIKE '%{t}%'" for t in titles)
            conditions.append(f"({title_clauses})")
        if industries:
            industry_clauses = " OR ".join(f"Account.Industry = '{i}'" for i in industries)
            conditions.append(f"({industry_clauses})")

        soql = (
            f"SELECT {', '.join(CONTACT_FIELDS)} FROM Contact "
            f"WHERE {' AND '.join(conditions)} "
            f"ORDER BY LastActivityDate DESC NULLS LAST LIMIT {limit}"
        )
        result = self._client.query_all(soql)
        return [self._to_prospect(record) for record in result.get("records", [])]

    def _to_prospect(self, record: dict[str, Any]) -> Prospect:
        account = record.get("Account") or {}
        last_activity = record.get("LastActivityDate")
        days_since_activity = None
        if last_activity:
            dt = datetime.fromisoformat(last_activity).replace(tzinfo=timezone.utc)
            days_since_activity = (datetime.now(timezone.utc) - dt).days

        prospect = Prospect(
            full_name=record.get("Name") or "",
            company=account.get("Name"),
            title=record.get("Title"),
            email=record.get("Email"),
            phone=record.get("Phone") or record.get("MobilePhone"),
            salesforce_contact_id=record.get("Id"),
            salesforce_account_id=account.get("Id"),
            industry=account.get("Industry"),
            company_size=account.get("NumberOfEmployees"),
            days_since_last_crm_activity=days_since_activity,
            sources={SourceSystem.SALESFORCE},
        )
        return prospect
