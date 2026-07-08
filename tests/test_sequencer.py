from gtm.models import Prospect
from gtm.sequencer import push_to_sequence


class FakeApollo:
    def __init__(self):
        self.created = []
        self.add_calls = []

    def create_contact(self, prospect):
        self.created.append(prospect.full_name)
        contact_id = f"contact-{len(self.created)}"
        prospect.apollo_person_id = contact_id
        return contact_id

    def add_to_sequence(self, sequence_id, contact_ids, sender_email_account_id):
        self.add_calls.append((sequence_id, contact_ids, sender_email_account_id))
        return {"status": "ok"}


def test_dry_run_makes_no_changes():
    apollo = FakeApollo()
    prospects = [Prospect(full_name="Ada Lovelace", email="ada@acme.com")]

    result = push_to_sequence(prospects, apollo, sequence_id="seq1", sender_email_account_id="acct1")

    assert result.dry_run is True
    assert result.would_enroll == ["Ada Lovelace"]
    assert result.enrolled == []
    assert apollo.add_calls == []
    assert apollo.created == []


def test_push_creates_contacts_and_enrolls():
    apollo = FakeApollo()
    prospects = [Prospect(full_name="Ada Lovelace", email="ada@acme.com")]

    result = push_to_sequence(prospects, apollo, sequence_id="seq1", sender_email_account_id="acct1", dry_run=False)

    assert result.dry_run is False
    assert result.enrolled == ["Ada Lovelace"]
    assert apollo.created == ["Ada Lovelace"]
    assert apollo.add_calls == [("seq1", ["contact-1"], "acct1")]


def test_prospects_without_email_are_skipped_not_pushed():
    apollo = FakeApollo()
    prospects = [Prospect(full_name="No Email")]

    result = push_to_sequence(prospects, apollo, sequence_id="seq1", sender_email_account_id="acct1", dry_run=False)

    assert result.skipped_no_email == ["No Email"]
    assert result.enrolled == []
    assert apollo.add_calls == []


def test_reuses_existing_apollo_contact_id_without_recreating():
    apollo = FakeApollo()
    prospects = [Prospect(full_name="Ada Lovelace", email="ada@acme.com", apollo_person_id="existing-1")]

    push_to_sequence(prospects, apollo, sequence_id="seq1", sender_email_account_id="acct1", dry_run=False)

    assert apollo.created == []
    assert apollo.add_calls == [("seq1", ["existing-1"], "acct1")]
