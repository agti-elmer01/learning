from gtm.matching import merge_prospects
from gtm.models import Prospect, SourceSystem


def test_merges_by_email():
    sf = [Prospect(full_name="Ada Lovelace", email="ada@example.com", sources={SourceSystem.SALESFORCE})]
    apollo = [Prospect(full_name="Ada Lovelace", email="ada@example.com", title="CTO", sources={SourceSystem.APOLLO})]

    merged = merge_prospects(sf, apollo)

    assert len(merged) == 1
    assert merged[0].title == "CTO"
    assert merged[0].sources == {SourceSystem.SALESFORCE, SourceSystem.APOLLO}


def test_merges_by_name_and_company_when_no_email():
    li = [Prospect(full_name="Grace Hopper", company="Acme Corp", sources={SourceSystem.LINKEDIN})]
    apollo = [Prospect(full_name="Grace Hopper", company="Acme Corp", email="grace@acme.com", sources={SourceSystem.APOLLO})]

    merged = merge_prospects(li, apollo)

    assert len(merged) == 1
    assert merged[0].email == "grace@acme.com"


def test_distinct_people_stay_separate():
    a = [Prospect(full_name="Grace Hopper", company="Acme Corp")]
    b = [Prospect(full_name="Grace Hopper", company="Other Inc")]

    merged = merge_prospects(a, b)

    assert len(merged) == 2


def test_existing_values_take_precedence_over_merged_in():
    a = [Prospect(full_name="Ada Lovelace", email="ada@example.com", title="Engineer")]
    b = [Prospect(full_name="Ada Lovelace", email="ada@example.com", title="Should Not Overwrite")]

    merged = merge_prospects(a, b)

    assert merged[0].title == "Engineer"
