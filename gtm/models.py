"""Unified data model that Salesforce, Apollo, and LinkedIn records get normalized into."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class SourceSystem(str, Enum):
    SALESFORCE = "salesforce"
    APOLLO = "apollo"
    LINKEDIN = "linkedin"


@dataclass
class IntentSignal:
    """A single piece of evidence that a prospect may be in buying mode."""

    label: str
    weight: float
    detail: str
    source: SourceSystem


@dataclass
class Prospect:
    """A person, merged across whichever source systems we found them in."""

    full_name: str
    company: str | None = None
    title: str | None = None
    email: str | None = None
    phone: str | None = None
    linkedin_url: str | None = None
    salesforce_contact_id: str | None = None
    salesforce_account_id: str | None = None
    apollo_person_id: str | None = None
    apollo_organization_id: str | None = None
    seniority: str | None = None
    industry: str | None = None
    company_size: int | None = None
    days_since_last_crm_activity: int | None = None
    recent_job_change: bool = False
    sources: set[SourceSystem] = field(default_factory=set)
    intent_signals: list[IntentSignal] = field(default_factory=list)
    intent_score: float = 0.0
    messaging_angles: list["MessagingAngle"] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def merge(self, other: "Prospect") -> None:
        """Fold another record of the same person into this one, preferring
        existing non-empty values and filling gaps from `other`."""
        for attr in (
            "company", "title", "email", "phone", "linkedin_url",
            "salesforce_contact_id", "salesforce_account_id",
            "apollo_person_id", "apollo_organization_id",
            "seniority", "industry", "company_size",
        ):
            if not getattr(self, attr) and getattr(other, attr):
                setattr(self, attr, getattr(other, attr))
        if other.days_since_last_crm_activity is not None and (
            self.days_since_last_crm_activity is None
            or other.days_since_last_crm_activity < self.days_since_last_crm_activity
        ):
            self.days_since_last_crm_activity = other.days_since_last_crm_activity
        self.recent_job_change = self.recent_job_change or other.recent_job_change
        self.sources |= other.sources
        self.intent_signals.extend(other.intent_signals)
        self.notes.extend(other.notes)


@dataclass
class MessagingAngle:
    label: str
    hook: str
    body: str
    cta: str
