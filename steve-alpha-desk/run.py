#!/usr/bin/env python3
"""
Steve Alpha Desk — entrypoint.

Usage:
    python run.py probe       # check key + discover the right endpoint paths
    python run.py cycle       # run one full briefing cycle (5 paid requests)
    python run.py report      # regenerate the evidence report from the ledger
    python run.py offline     # build a briefing from a saved SERP fixture (no API, no cost)

Set ACEDATACLOUD_API_TOKEN first (see .env.example).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from alpha_desk.ace import (  # noqa: E402
    AceClient, AceError, EvidenceLedger, SEARCH_PATH, TTS_PATH,
    IMAGE_GENERATE_PATH,
)
from alpha_desk.brief import build_briefing  # noqa: E402
from alpha_desk.pipeline import (  # noqa: E402
    DEFAULT_TOPICS, render_evidence_report, run_cycle,
)

OUT_DIR = ROOT / "out"
EVIDENCE_DIR = ROOT / "evidence"
LEDGER_PATH = EVIDENCE_DIR / "ace_ledger.jsonl"


def _load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def cmd_probe(_args: argparse.Namespace) -> int:
    """
    Cheapest possible sanity check before spending credits.

    Ace does not publish REST paths for SERP or Fish, so this reports which
    paths the project will use and how to override them. It makes exactly ONE
    billable call (a 1-word search) to confirm the key works end to end.
    """
    print("Configured paths:")
    print(f"  search : {SEARCH_PATH}   (override: ACE_SEARCH_PATH)")
    print(f"  tts    : {TTS_PATH}   (override: ACE_TTS_PATH)")
    print(f"  image  : {IMAGE_GENERATE_PATH}   (verified in Ace docs)")
    print()

    try:
        with AceClient(ledger=EvidenceLedger(LEDGER_PATH)) as client:
            print("Token accepted by client-side validation.")
            print("Making ONE billable probe search ('solana')…")
            resp = client.google_search("solana", country="us")
            keys = sorted(resp.keys()) if isinstance(resp, dict) else []
            print(f"  OK. Response keys: {keys[:12]}")
            print()
            print("If the result shape above does not include an obvious list "
                  "of results, open alpha_desk/brief.py and extend "
                  "`_iter_results` with the right container key.")
            return 0
    except AceError as exc:
        print(f"\nPROBE FAILED: {exc}\n", file=sys.stderr)
        print("Most likely causes:", file=sys.stderr)
        print("  • ACEDATACLOUD_API_TOKEN unset or wrong "
              "(get one at platform.acedata.cloud/console/applications)",
              file=sys.stderr)
        print(f"  • The SERP REST path is not {SEARCH_PATH}. "
              "Set ACE_SEARCH_PATH=... and retry, or use the MCP server "
              "https://serp.mcp.acedata.cloud/mcp instead.", file=sys.stderr)
        return 1


def cmd_cycle(args: argparse.Namespace) -> int:
    try:
        with AceClient(ledger=EvidenceLedger(LEDGER_PATH)) as client:
            print("Running Steve Alpha Desk cycle "
                  "(serialized; trial accounts allow 1 billable call at a time)…")
            result = run_cycle(
                client,
                out_dir=OUT_DIR,
                make_image=not args.no_image,
                make_audio=not args.no_audio,
            )
            print()
            print(f"Billable calls this cycle : {result.billable_calls}")
            print(f"Briefing                  : {result.briefing_md_path}")
            print(f"Narration script          : {result.narration_path}")
            if result.errors:
                print("\nErrors:")
                for e in result.errors:
                    print(f"  - {e}")

            report = render_evidence_report(client)
            EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
            report_path = EVIDENCE_DIR / "ACE_EVIDENCE.md"
            report_path.write_text(report, encoding="utf-8")
            print(f"\nEvidence report           : {report_path}")

            paid = len(client.ledger.paid_successful())
            print(f"Successful paid requests  : {paid} / 5 required")
            return 0 if not result.errors else 2
    except AceError as exc:
        print(f"\nFAILED: {exc}", file=sys.stderr)
        return 1


def cmd_report(_args: argparse.Namespace) -> int:
    try:
        with AceClient(ledger=EvidenceLedger(LEDGER_PATH)) as client:
            report = render_evidence_report(client)
            EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
            path = EVIDENCE_DIR / "ACE_EVIDENCE.md"
            path.write_text(report, encoding="utf-8")
            print(report)
            print(f"\nWritten to {path}")
            return 0
    except AceError as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1


def cmd_offline(args: argparse.Namespace) -> int:
    """
    Build a briefing from saved SERP JSON. Costs nothing, touches no network.
    Use this to develop the parser and the content before spending credits.
    """
    fixture = Path(args.fixture)
    if not fixture.exists():
        print(f"No fixture at {fixture}", file=sys.stderr)
        return 1
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    raw = [(DEFAULT_TOPICS[0][0], payload)]
    brief = build_briefing(raw)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "briefing-offline.md"
    out.write_text(brief.to_markdown(), encoding="utf-8")
    print(brief.to_markdown())
    print(f"\nWritten to {out}")
    print(f"\n--- narration ({len(brief.to_narration())} chars) ---")
    print(brief.to_narration())
    return 0


def main() -> int:
    _load_dotenv()
    p = argparse.ArgumentParser(prog="run.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("probe", help="validate key + endpoint (1 billable call)"
                   ).set_defaults(func=cmd_probe)

    c = sub.add_parser("cycle", help="run one full briefing cycle")
    c.add_argument("--no-image", action="store_true", help="skip image generation")
    c.add_argument("--no-audio", action="store_true", help="skip TTS")
    c.set_defaults(func=cmd_cycle)

    sub.add_parser("report", help="regenerate evidence report from ledger"
                   ).set_defaults(func=cmd_report)

    o = sub.add_parser("offline", help="build a briefing from a saved fixture")
    o.add_argument("--fixture", default=str(ROOT / "fixtures" / "serp_sample.json"))
    o.set_defaults(func=cmd_offline)

    args = p.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
