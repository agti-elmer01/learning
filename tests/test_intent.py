from gtm.intent import classify, score_prospect
from gtm.models import IntentSignal, Prospect, SourceSystem


def test_no_signals_scores_zero_and_cold():
    p = Prospect(full_name="No Signal")
    assert score_prospect(p) == 0.0
    assert classify(p.intent_score) == "cold"


def test_recent_job_change_adds_warm_signal():
    p = Prospect(full_name="New Hire", recent_job_change=True)
    score_prospect(p)
    assert p.intent_score > 0
    assert any(s.label == "recent_job_change" for s in p.intent_signals)
    assert classify(p.intent_score) == "warm"


def test_recent_crm_activity_adds_signal():
    p = Prospect(full_name="Engaged Lead", days_since_last_crm_activity=3)
    score_prospect(p)
    assert any(s.label == "recent_crm_activity" for s in p.intent_signals)


def test_stale_crm_activity_does_not_add_signal():
    p = Prospect(full_name="Stale Lead", days_since_last_crm_activity=180)
    score_prospect(p)
    assert not any(s.label == "recent_crm_activity" for s in p.intent_signals)


def test_combined_signals_reach_hot_tier():
    p = Prospect(full_name="Hot Lead", recent_job_change=True, days_since_last_crm_activity=1)
    p.intent_signals.append(
        IntentSignal(label="intent_topic", weight=1.0, detail="researching category", source=SourceSystem.APOLLO)
    )
    score_prospect(p)
    assert classify(p.intent_score) == "hot"


def test_scoring_is_idempotent():
    p = Prospect(full_name="Repeat Score", recent_job_change=True)
    score_prospect(p)
    first_score = p.intent_score
    score_prospect(p)
    assert p.intent_score == first_score
    assert len([s for s in p.intent_signals if s.label == "recent_job_change"]) == 1
