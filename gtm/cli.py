"""Command-line entrypoint.

Examples:
  # Dry run: build + score + draft, write a CSV, enroll nobody
  python -m gtm.cli run \\
      --title "VP Sales" --title "Head of Revenue" \\
      --industry "Computer Software" \\
      --linkedin-csv exports/Connections.csv \\
      --sender-company "Aether Global" \\
      --sender-value-prop "We cut GTM list-building time from days to minutes" \\
      --out prospects.csv

  # Real push: also requires --sequence-id and --sender-email-account-id,
  # found via `python -m gtm.cli sequences` first.
  python -m gtm.cli run ... --sequence-id <id> --sender-email-account-id <id> --push

  # List your Apollo sequences (to get a --sequence-id)
  python -m gtm.cli sequences
"""
from __future__ import annotations

import argparse
import sys

from gtm.config import load_settings
from gtm.connectors.apollo import ApolloConnector
from gtm.messaging import SenderContext
from gtm.pipeline import ICPFilter, run
from gtm.reporting import export_csv, export_json


def _cmd_run(args: argparse.Namespace) -> int:
    settings = load_settings()

    if not settings.salesforce.is_configured and not settings.apollo.is_configured:
        print("Neither Salesforce nor Apollo is configured -- nothing to search. "
              "Set SF_* or APOLLO_API_KEY env vars, see .env.example.", file=sys.stderr)
        return 1

    icp = ICPFilter(
        titles=args.title,
        industries=args.industry,
        employee_ranges=args.employee_range,
        locations=args.location,
    )
    sender = SenderContext(
        company_name=args.sender_company,
        value_prop=args.sender_value_prop,
        proof_points=args.sender_proof_points or "",
    )

    if args.push and not (args.sequence_id and args.sender_email_account_id):
        print("--push requires --sequence-id and --sender-email-account-id", file=sys.stderr)
        return 1

    if args.push:
        confirm = input(
            f"This will enroll qualified (hot/warm) prospects into Apollo "
            f"sequence {args.sequence_id!r} and send real outreach. Type 'yes' to proceed: "
        )
        if confirm.strip().lower() != "yes":
            print("Aborted -- no changes made.")
            return 1

    result = run(
        settings,
        icp,
        sender,
        linkedin_csv_paths=args.linkedin_csv,
        min_intent_score_for_drafting=args.min_score_for_drafting,
        sequence_id=args.sequence_id,
        sender_email_account_id=args.sender_email_account_id,
        push=args.push,
        reveal_phone=args.reveal_phone,
    )

    if args.out.endswith(".json"):
        export_json(result.prospects, args.out)
    else:
        export_csv(result.prospects, args.out)
    print(f"Wrote {len(result.prospects)} prospects to {args.out}")

    if result.push_result:
        pr = result.push_result
        if pr.dry_run:
            print(f"[dry run] Would enroll {len(pr.would_enroll)} prospects into sequence {pr.sequence_id}")
        else:
            print(f"Enrolled {len(pr.enrolled)} prospects into sequence {pr.sequence_id}")
        if pr.skipped_no_email:
            print(f"Skipped {len(pr.skipped_no_email)} prospects with no email on file")
    return 0


def _cmd_sequences(args: argparse.Namespace) -> int:
    settings = load_settings()
    if not settings.apollo.is_configured:
        print("Apollo is not configured. Set APOLLO_API_KEY.", file=sys.stderr)
        return 1
    apollo = ApolloConnector(settings.apollo)
    for seq in apollo.search_sequences(name_contains=args.name):
        print(f"{seq.get('id')}\t{seq.get('name')}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gtm")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Search, score, draft, and optionally push a prospect list")
    run_parser.add_argument("--title", action="append", default=[], help="Target job title (repeatable)")
    run_parser.add_argument("--industry", action="append", default=[], help="Target industry (repeatable)")
    run_parser.add_argument("--employee-range", action="append", default=[], help="e.g. '51,200' (repeatable)")
    run_parser.add_argument("--location", action="append", default=[], help="Target location (repeatable)")
    run_parser.add_argument("--linkedin-csv", action="append", default=[], help="Path to a LinkedIn export CSV (repeatable)")
    run_parser.add_argument("--sender-company", required=True)
    run_parser.add_argument("--sender-value-prop", required=True)
    run_parser.add_argument("--sender-proof-points", default="")
    run_parser.add_argument("--min-score-for-drafting", type=float, default=1.5,
                             help="Only draft messaging for prospects at/above this intent score (default: warm tier)")
    run_parser.add_argument("--sequence-id", default=None)
    run_parser.add_argument("--sender-email-account-id", default=None)
    run_parser.add_argument("--reveal-phone", action="store_true", help="Also enrich phone numbers (consumes more Apollo credits)")
    run_parser.add_argument("--push", action="store_true", help="Actually enroll prospects (default is dry-run)")
    run_parser.add_argument("--out", default="prospects.csv", help="Output path, .csv or .json")
    run_parser.set_defaults(func=_cmd_run)

    seq_parser = subparsers.add_parser("sequences", help="List Apollo sequences to find a --sequence-id")
    seq_parser.add_argument("--name", default=None, help="Filter by name substring")
    seq_parser.set_defaults(func=_cmd_sequences)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
