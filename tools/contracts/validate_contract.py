#!/usr/bin/env python3
"""Validate the P0.3 structured contract and separated task scenarios."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from contract_model import read_json, validate_contract


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", required=True, type=Path)
    parser.add_argument("--scenarios", required=True, type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        contract = read_json(args.contract)
        scenarios = read_json(args.scenarios)
        errors = validate_contract(contract, scenarios)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        errors = [str(exc)]
    result = {"status": "passed" if not errors else "failed", "errors": errors}
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"Contract validation: {result['status']}")
        for error in errors:
            print(f"- {error}")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
