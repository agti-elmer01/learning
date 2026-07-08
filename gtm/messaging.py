"""Drafts 3 distinct messaging angles per prospect using Claude, grounded in
the prospect's firmographics and the specific intent signals that flagged
them -- not generic templated copy.

The three angles are deliberately structured around different psychological
hooks so a rep (or an A/B test in the sequence) has real variation to work
with:
  1. trigger_event -- ties the outreach to a concrete, timestamped signal
     (job change, intent surge, recent CRM activity)
  2. problem_led    -- leads with a pain point common to their role/industry
  3. peer_proof     -- leads with social proof / how similar companies use it
"""
from __future__ import annotations

import json
from dataclasses import dataclass

from gtm.config import AnthropicConfig
from gtm.models import MessagingAngle, Prospect

ANGLE_LABELS = ("trigger_event", "problem_led", "peer_proof")


@dataclass(frozen=True)
class SenderContext:
    """Who's sending, so drafts are grounded in a real offer instead of
    generic SaaS boilerplate."""

    company_name: str
    value_prop: str
    proof_points: str = ""
    sender_name: str = ""


_SYSTEM_PROMPT = """You are a B2B SDR copywriter. Given one prospect's profile and \
the reasons they were flagged as being in buying mode, draft exactly 3 short \
outbound message angles a rep could send (LinkedIn or email). Each angle must \
use a different persuasion strategy: trigger_event, problem_led, peer_proof. \
Keep each message under 80 words, concrete, no generic filler like "I hope \
this finds you well" and no unverifiable claims. Respond with ONLY valid JSON, \
no prose outside the JSON."""


def _build_user_prompt(prospect: Prospect, sender: SenderContext) -> str:
    signals = "\n".join(f"- {s.label}: {s.detail}" for s in prospect.intent_signals) or "- none recorded"
    return f"""Sender:
  Company: {sender.company_name}
  Value proposition: {sender.value_prop}
  Proof points: {sender.proof_points or "none provided"}

Prospect:
  Name: {prospect.full_name}
  Title: {prospect.title or "unknown"}
  Company: {prospect.company or "unknown"}
  Industry: {prospect.industry or "unknown"}
  Company size: {prospect.company_size or "unknown"}

Buying-mode signals that flagged this prospect:
{signals}

Return JSON exactly in this shape:
{{"angles": [
  {{"label": "trigger_event", "hook": "...", "body": "...", "cta": "..."}},
  {{"label": "problem_led", "hook": "...", "body": "...", "cta": "..."}},
  {{"label": "peer_proof", "hook": "...", "body": "...", "cta": "..."}}
]}}"""


def draft_angles(prospect: Prospect, sender: SenderContext, config: AnthropicConfig) -> list[MessagingAngle]:
    if not config.is_configured:
        raise ValueError("Anthropic is not configured. Set ANTHROPIC_API_KEY in your environment.")

    import anthropic  # lazy import: optional dependency

    client = anthropic.Anthropic(api_key=config.api_key)
    response = client.messages.create(
        model=config.model,
        max_tokens=1024,
        system=_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": _build_user_prompt(prospect, sender)}],
    )
    text = "".join(block.text for block in response.content if block.type == "text")
    payload = json.loads(text)

    angles = [
        MessagingAngle(label=a["label"], hook=a["hook"], body=a["body"], cta=a["cta"])
        for a in payload["angles"]
    ]
    prospect.messaging_angles = angles
    return angles


def draft_angles_for_all(
    prospects: list[Prospect], sender: SenderContext, config: AnthropicConfig
) -> list[Prospect]:
    for prospect in prospects:
        draft_angles(prospect, sender, config)
    return prospects
