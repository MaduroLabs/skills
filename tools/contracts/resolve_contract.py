#!/usr/bin/env python3
"""Resolve a P0.3 contract scenario without mutating the contract."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from contract_model import read_json, resolve, validate_contract


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", required=True, type=Path)
    parser.add_argument("--scenarios", required=True, type=Path)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        contract = read_json(args.contract)
        scenarios_doc = read_json(args.scenarios)
        errors = validate_contract(contract, scenarios_doc)
        scenario = next((item for item in scenarios_doc["scenarios"] if item.get("id") == args.scenario), None)
        if scenario is None:
            errors.append(f"unknown scenario: {args.scenario}")
        if errors:
            result = {"status": "failed", "errors": errors}
        else:
            result = resolve(contract, scenario, scenarios_doc.get("evaluatedAt"))
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        result = {"status": "failed", "errors": [str(exc)]}
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"{result.get('scenarioId', args.scenario)}: {result.get('status')} ({result.get('decisionCode')})")
        for reason in result.get("reasons", result.get("errors", [])):
            print(f"- {reason}")
    return 0 if result.get("status") in {"allowed", "blocked", "awaiting-approval"} else 1


if __name__ == "__main__":
    sys.exit(main())
