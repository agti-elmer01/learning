import json
import sys
import types

import pytest

from gtm.config import AnthropicConfig
from gtm.messaging import SenderContext, draft_angles
from gtm.models import IntentSignal, Prospect, SourceSystem


class _FakeBlock:
    def __init__(self, text):
        self.type = "text"
        self.text = text


class _FakeResponse:
    def __init__(self, payload):
        self.content = [_FakeBlock(json.dumps(payload))]


class _FakeMessages:
    def __init__(self, payload):
        self._payload = payload
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return _FakeResponse(self._payload)


class _FakeAnthropicClient:
    def __init__(self, payload, api_key=None):
        self.messages = _FakeMessages(payload)


def _install_fake_anthropic(monkeypatch, payload):
    fake_module = types.ModuleType("anthropic")
    fake_module.Anthropic = lambda api_key=None: _FakeAnthropicClient(payload, api_key=api_key)
    monkeypatch.setitem(sys.modules, "anthropic", fake_module)
    return fake_module


VALID_PAYLOAD = {
    "angles": [
        {"label": "trigger_event", "hook": "h1", "body": "b1", "cta": "c1"},
        {"label": "problem_led", "hook": "h2", "body": "b2", "cta": "c2"},
        {"label": "peer_proof", "hook": "h3", "body": "b3", "cta": "c3"},
    ]
}


def test_draft_angles_returns_three_distinct_angles(monkeypatch):
    _install_fake_anthropic(monkeypatch, VALID_PAYLOAD)
    prospect = Prospect(full_name="Ada Lovelace", title="VP Eng", company="Acme")
    prospect.intent_signals.append(
        IntentSignal(label="recent_job_change", weight=2.0, detail="new role", source=SourceSystem.APOLLO)
    )
    sender = SenderContext(company_name="Aether", value_prop="Faster GTM lists")
    config = AnthropicConfig(api_key="test-key")

    angles = draft_angles(prospect, sender, config)

    assert [a.label for a in angles] == ["trigger_event", "problem_led", "peer_proof"]
    assert prospect.messaging_angles == angles


def test_draft_angles_requires_configured_api_key():
    prospect = Prospect(full_name="Ada Lovelace")
    sender = SenderContext(company_name="Aether", value_prop="x")
    config = AnthropicConfig(api_key=None)

    with pytest.raises(ValueError):
        draft_angles(prospect, sender, config)
