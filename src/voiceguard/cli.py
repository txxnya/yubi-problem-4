"""Command line interface for VoiceGuard."""

from __future__ import annotations

import argparse
import json
import sys

from .streaming import audit_jsonl


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="voiceguard", description="Audit autonomous voice-agent call transcripts."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    audit_parser = subparsers.add_parser("audit", help="Audit a JSONL file of calls")
    audit_parser.add_argument("--input", required=True, help="Input JSONL call records")
    audit_parser.add_argument("--output", required=True, help="Output JSONL audit results")
    audit_parser.add_argument(
        "--errors", default="audit-errors.jsonl", help="Malformed-record output file"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        summary = audit_jsonl(args.input, args.output, args.errors)
    except OSError as exc:
        print(f"I/O error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(summary, indent=2))
    return 0 if summary["invalid_records"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
