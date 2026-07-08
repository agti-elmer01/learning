# GTM Prospecting Pipeline

Finds prospects who look like they're in buying mode, drafts 3 distinct
outbound messaging angles for each with Claude, and stages them for review
before pushing into an Apollo.io sequence.

Sources combined:
- **Salesforce** -- your existing Contacts, plus activity recency as an
  intent signal
- **Apollo.io** -- B2B prospecting search, email/phone enrichment, intent
  topics, and sequence enrollment
- **LinkedIn / Sales Navigator** -- via CSV export (see below for why)

## Why LinkedIn is CSV-only

LinkedIn has no public API for exporting Sales Navigator search results or
your connections, and scraping the site violates its Terms of Service. This
tool does not attempt either. Instead:

1. Connections: `https://www.linkedin.com/mypreferences/d/download-my-data`
   -> request an export -> use the `Connections.csv` file.
2. Sales Navigator: from a saved search or lead list, use the UI's own
   **Export** action to get a CSV.

Point `--linkedin-csv` at either file; column-name variants across export
vintages are handled automatically.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env   # fill in the credentials you have; any subset works
```

You don't need all three integrations configured. Salesforce-only,
Apollo-only, or both both work; messaging drafts require `ANTHROPIC_API_KEY`.

## Usage

```bash
# 1. Find your target sequence's ID
python -m gtm.cli sequences --name "outbound"

# 2. Dry run: search, merge, enrich, score, draft, export -- no outreach sent
python -m gtm.cli run \
  --title "VP Sales" --title "Head of Revenue" \
  --industry "Computer Software" \
  --employee-range "51,200" \
  --linkedin-csv ~/Downloads/Connections.csv \
  --sender-company "Aether Global" \
  --sender-value-prop "We cut GTM list-building time from days to minutes" \
  --sender-proof-points "Used by 40+ RevOps teams; average 3x reply rate" \
  --out prospects.csv

# 3. Review prospects.csv (name, title, company, intent tier, why they were
#    flagged, and all 3 drafted angles per person)

# 4. Only once you're happy with the list, push the hot/warm tier into the
#    sequence. Requires explicit --push and a typed "yes" confirmation.
python -m gtm.cli run ... \
  --sequence-id <id-from-step-1> \
  --sender-email-account-id <apollo-mailbox-id> \
  --push
```

## How "buying mode" is scored

`gtm/intent.py` is an explainable, additive scorer -- every prospect carries
the exact signals that got them flagged, not just a black-box number:

| Signal | Weight | Source |
|---|---|---|
| Apollo intent topic surge | topic-specific | Apollo |
| Recent job change into role | 2.0 | Apollo employment history |
| Salesforce activity in last 14 days | 1.5 | Salesforce |

Score >= 3.0 -> **hot**, >= 1.5 -> **warm**, else **cold**. Only hot/warm
prospects are eligible for `--push`. Tune thresholds/weights in
`gtm/intent.py` to match what "buying mode" means for your business.

## The 3 messaging angles

For each prospect, `gtm/messaging.py` asks Claude for exactly 3 angles tied
to that person's specific signals and firmographics:

1. **trigger_event** -- references the concrete signal that flagged them
2. **problem_led** -- leads with a pain point common to their role/industry
3. **peer_proof** -- leads with social proof from similar companies

These are exported for review (`prospects.csv`/`.json`) rather than
auto-injected into sequence steps -- Apollo sequence templates are shared
across every enrolled contact, so a rep picks the angle that fits and
pastes it in, or uses it for 1:1 follow-up.

## Safety model

- Every read-only stage (search, enrich, score, draft) runs freely.
- `push_to_sequence` defaults to `dry_run=True`; the CLI's `--push` flag is
  required to send anything, and it prompts for a typed `yes` first.
- No credentials are hardcoded; everything comes from environment
  variables (`.env.example`).

## Tests

```bash
pip install pytest
pytest
```

All connector calls are mocked/faked in tests -- no network access or real
credentials required to run the suite.

## Known limitations

- Name matching across sources is exact-normalized (case/whitespace only),
  not fuzzy -- nicknames, maiden names, or typos will show up as separate
  prospects rather than being merged.
- LinkedIn ingestion is a point-in-time CSV snapshot, not a live sync.
- Per-contact sequence step personalization isn't supported by Apollo's
  API; the 3 angles are reference material for the rep, not auto-injected
  copy.
