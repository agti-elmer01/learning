import gtm.pipeline as pipeline_module
from gtm.config import ApolloConfig, AnthropicConfig, Settings, SalesforceConfig
from gtm.messaging import SenderContext
from gtm.models import Prospect, SourceSystem
from gtm.pipeline import ICPFilter, run


class FakeApolloConnector:
    def __init__(self, config):
        self.config = config
        self.enrich_calls = []

    def search_people(self, **kwargs):
        return [Prospect(full_name="New Prospect", company="Acme", email=None, sources={SourceSystem.APOLLO})]

    def enrich(self, prospects, reveal_phone=False):
        self.enrich_calls.append([p.full_name for p in prospects])
        for p in prospects:
            p.email = f"{p.full_name.lower().replace(' ', '.')}@acme.com"


class FakeSalesforceConnector:
    def __init__(self, config):
        self.config = config

    def search_contacts(self, **kwargs):
        return [Prospect(full_name="Existing Contact", company="Acme", email="existing@acme.com",
                          days_since_last_crm_activity=2, sources={SourceSystem.SALESFORCE})]


def _settings(sf_configured=True, apollo_configured=True, anthropic_configured=False):
    return Settings(
        salesforce=SalesforceConfig(
            username="u" if sf_configured else None,
            password="p" if sf_configured else None,
            security_token="t" if sf_configured else None,
        ),
        apollo=ApolloConfig(api_key="k" if apollo_configured else None),
        anthropic=AnthropicConfig(api_key="a" if anthropic_configured else None),
    )


def test_run_merges_salesforce_and_apollo_and_scores(monkeypatch):
    monkeypatch.setattr(pipeline_module, "SalesforceConnector", FakeSalesforceConnector)
    monkeypatch.setattr(pipeline_module, "ApolloConnector", FakeApolloConnector)

    settings = _settings()
    sender = SenderContext(company_name="Aether", value_prop="x")

    result = run(settings, ICPFilter(titles=["VP Sales"]), sender)

    names = {p.full_name for p in result.prospects}
    assert names == {"Existing Contact", "New Prospect"}
    # Salesforce contact had recent activity -> should have a nonzero intent score
    existing = next(p for p in result.prospects if p.full_name == "Existing Contact")
    assert existing.intent_score > 0
    assert result.push_result is None


def test_run_skips_salesforce_when_not_configured(monkeypatch):
    monkeypatch.setattr(pipeline_module, "SalesforceConnector", FakeSalesforceConnector)
    monkeypatch.setattr(pipeline_module, "ApolloConnector", FakeApolloConnector)

    settings = _settings(sf_configured=False)
    sender = SenderContext(company_name="Aether", value_prop="x")

    result = run(settings, ICPFilter(), sender)

    names = {p.full_name for p in result.prospects}
    assert names == {"New Prospect"}


def test_run_enriches_prospects_missing_email(monkeypatch):
    monkeypatch.setattr(pipeline_module, "SalesforceConnector", FakeSalesforceConnector)
    monkeypatch.setattr(pipeline_module, "ApolloConnector", FakeApolloConnector)

    settings = _settings()
    sender = SenderContext(company_name="Aether", value_prop="x")

    result = run(settings, ICPFilter(), sender)

    new_prospect = next(p for p in result.prospects if p.full_name == "New Prospect")
    assert new_prospect.email == "new.prospect@acme.com"


def test_run_push_defaults_to_dry_run(monkeypatch):
    monkeypatch.setattr(pipeline_module, "SalesforceConnector", FakeSalesforceConnector)
    monkeypatch.setattr(pipeline_module, "ApolloConnector", FakeApolloConnector)

    settings = _settings()
    sender = SenderContext(company_name="Aether", value_prop="x")

    result = run(
        settings, ICPFilter(), sender,
        min_intent_score_for_drafting=0.0,
        sequence_id="seq1",
        sender_email_account_id="acct1",
    )

    assert result.push_result is not None
    assert result.push_result.dry_run is True
