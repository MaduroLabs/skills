#!/usr/bin/env python3
"""Run deterministic P0.1 routing fixtures against the three-layer registry."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]


def read_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def route_case(case: dict[str, Any], atomic_capabilities: list[dict[str, Any]], skills: list[dict[str, Any]]) -> dict[str, Any]:
    atomic_by_id = {atomic["id"]: atomic for atomic in atomic_capabilities}
    skills_by_id = {skill["id"]: skill for skill in skills}
    skill_by_atomic = {atomic_id: skill for skill in skills for atomic_id in skill.get("ownedAtomicCapabilityIds", [])}
    tags = set(case.get("intentTags", []))
    selected_atomic_ids: list[str] = []
    if case.get("requiresOrchestration") and "CAP-22.01" in atomic_by_id:
        selected_atomic_ids.append("CAP-22.01")
    for atomic in atomic_capabilities:
        atomic_id = atomic["id"]
        conditions = atomic.get("activationConditions", {})
        activation_tags = set(conditions.get("intentTags", []))
        if activation_tags.intersection(tags) and atomic_id not in selected_atomic_ids:
            selected_atomic_ids.append(atomic_id)
    selected_atomic_ids.sort(key=lambda atomic_id: atomic_by_id[atomic_id].get("selectionPriority", 999))

    selected_skill_ids: list[str] = []
    for atomic_id in selected_atomic_ids:
        owner_skill_id = atomic_by_id[atomic_id]["ownerSkillId"]
        if owner_skill_id not in selected_skill_ids:
            selected_skill_ids.append(owner_skill_id)

    mandatory_skill_ids = list(case.get("mandatorySkillIds", []))
    missing_skill_ids = [skill_id for skill_id in mandatory_skill_ids if skill_id not in skills_by_id]
    missing_skill_ids.extend(skill_id for skill_id in mandatory_skill_ids if skill_id in skills_by_id and skill_id not in selected_skill_ids)
    missing_skill_ids = list(dict.fromkeys(missing_skill_ids))

    mandatory_atomic_ids = list(case.get("mandatoryAtomicCapabilityIds", []))
    missing_atomic_ids = [atomic_id for atomic_id in mandatory_atomic_ids if atomic_id not in atomic_by_id]
    missing_atomic_ids.extend(atomic_id for atomic_id in mandatory_atomic_ids if atomic_id in atomic_by_id and atomic_id not in selected_atomic_ids)
    missing_atomic_ids = list(dict.fromkeys(missing_atomic_ids))

    return {
        "caseId": case["id"],
        "task": case.get("task", ""),
        "selectedAtomicCapabilityIds": selected_atomic_ids,
        "selectedSkillIds": selected_skill_ids,
        "selectedSkillNames": [skills_by_id[skill_id]["name"] for skill_id in selected_skill_ids],
        "missingMandatorySkillIds": missing_skill_ids,
        "missingMandatoryAtomicCapabilityIds": missing_atomic_ids,
        "protectedBehaviors": case.get("protectedBehaviors", []),
        "status": "blocked" if missing_skill_ids or missing_atomic_ids else "ready",
    }


def run() -> dict[str, Any]:
    atomic_capabilities = read_json(ROOT / "registry" / "capabilities.json")["atomicCapabilities"]
    skills = read_json(ROOT / "registry" / "skills.json")["skills"]
    cases = read_json(ROOT / "registry" / "routing-cases.json")["cases"]
    results: list[dict[str, Any]] = []
    failures: list[str] = []
    for case in cases:
        result = route_case(case, atomic_capabilities, skills)
        expected = case.get("expected", {})
        checks = {
            "status": result["status"] == expected.get("status"),
            "skillIds": result["selectedSkillIds"] == expected.get("skillIds", []),
            "missingSkillIds": result["missingMandatorySkillIds"] == expected.get("missingSkillIds", []),
            "missingAtomicCapabilityIds": result["missingMandatoryAtomicCapabilityIds"] == expected.get("missingAtomicCapabilityIds", []),
            "forbiddenSkillIds": not set(result["selectedSkillIds"]).intersection(expected.get("forbiddenSkillIds", [])),
        }
        result["checks"] = checks
        result["passed"] = all(checks.values())
        if not result["passed"]:
            failures.append(case["id"])
        results.append(result)
    return {
        "status": "passed" if not failures else "failed",
        "caseCount": len(results),
        "passedCaseCount": sum(1 for result in results if result["passed"]),
        "failures": failures,
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit machine-readable output")
    args = parser.parse_args()
    result = run()
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"Routing probe: {result['status']} ({result['passedCaseCount']}/{result['caseCount']} cases)")
        for item in result["results"]:
            selected = ", ".join(item["selectedSkillIds"]) or "none"
            missing_skills = ", ".join(item["missingMandatorySkillIds"]) or "none"
            missing_atomic = ", ".join(item["missingMandatoryAtomicCapabilityIds"]) or "none"
            print(f"- {item['caseId']}: {item['status']}; skills=[{selected}]; missingSkills=[{missing_skills}]; missingAtomic=[{missing_atomic}]")
            if not item["passed"]:
                print(f"  checks={item['checks']}")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
