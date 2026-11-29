#!/usr/bin/env python3
"""Validate the P0.1 skill, capability-domain, and atomic-capability registries."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
CAPABILITIES_PATH = ROOT / "registry" / "capabilities.json"
SKILLS_PATH = ROOT / "registry" / "skills.json"
CASES_PATH = ROOT / "registry" / "routing-cases.json"
SKILL_ID = re.compile(r"^[A-Z]{2}-\d{2}$")
DOMAIN_ID = re.compile(r"^CAP-\d+$")
ATOMIC_ID = re.compile(r"^CAP-\d+\.\d+$")
NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def read_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"{path}: top-level value must be an object")
    return value


def frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"{path}: missing YAML frontmatter")
    end = text.find("\n---", 4)
    if end == -1:
        raise ValueError(f"{path}: unterminated YAML frontmatter")
    fields: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            raise ValueError(f"{path}: unsupported frontmatter line: {line}")
        key, value = line.split(":", 1)
        fields[key.strip()] = value.strip().strip('"\'')
    return fields


def duplicates(values: list[str]) -> list[str]:
    return sorted({value for value in values if values.count(value) > 1})


def validate() -> dict[str, Any]:
    errors: list[str] = []
    try:
        capabilities_doc = read_json(CAPABILITIES_PATH)
        skills_doc = read_json(SKILLS_PATH)
        cases_doc = read_json(CASES_PATH)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return {"status": "failed", "errors": [str(exc)], "capabilityDomainCount": 0, "atomicCapabilityCount": 0, "skillCount": 0}

    domains = capabilities_doc.get("capabilityDomains")
    atomic_capabilities = capabilities_doc.get("atomicCapabilities")
    skills = skills_doc.get("skills")
    cases = cases_doc.get("cases")
    if not isinstance(domains, list):
        errors.append("capabilities.json: capabilityDomains must be a list")
        domains = []
    if not isinstance(atomic_capabilities, list):
        errors.append("capabilities.json: atomicCapabilities must be a list")
        atomic_capabilities = []
    if not isinstance(skills, list):
        errors.append("skills.json: skills must be a list")
        skills = []
    if not isinstance(cases, list):
        errors.append("routing-cases.json: cases must be a list")
        cases = []

    domain_ids = [item.get("id", "") for item in domains if isinstance(item, dict)]
    atomic_ids = [item.get("id", "") for item in atomic_capabilities if isinstance(item, dict)]
    skill_ids = [item.get("id", "") for item in skills if isinstance(item, dict)]
    skill_names = [item.get("name", "") for item in skills if isinstance(item, dict)]
    for label, values in (("capability domain IDs", domain_ids), ("atomic capability IDs", atomic_ids), ("skill IDs", skill_ids), ("skill names", skill_names)):
        for value in duplicates(values):
            errors.append(f"duplicate {label}: {value}")

    domains_by_id = {item.get("id"): item for item in domains if isinstance(item, dict) and item.get("id")}
    atomic_by_id = {item.get("id"): item for item in atomic_capabilities if isinstance(item, dict) and item.get("id")}
    skills_by_id = {item.get("id"): item for item in skills if isinstance(item, dict) and item.get("id")}

    for domain in domains:
        if not isinstance(domain, dict):
            errors.append("capabilities.json: every capability domain must be an object")
            continue
        domain_id = domain.get("id", "")
        if not DOMAIN_ID.match(domain_id):
            errors.append(f"invalid capability domain ID: {domain_id}")
        if not NAME.match(domain.get("name", "")):
            errors.append(f"invalid capability domain name: {domain.get('name', '')}")
        for atomic_id in domain.get("atomicCapabilityIds", []):
            if atomic_id not in atomic_by_id:
                errors.append(f"{domain_id}: unresolved atomic capability: {atomic_id}")

    for atomic in atomic_capabilities:
        if not isinstance(atomic, dict):
            errors.append("capabilities.json: every atomic capability must be an object")
            continue
        atomic_id = atomic.get("id", "")
        domain_id = atomic.get("domainId", "")
        owner_skill_id = atomic.get("ownerSkillId", "")
        if not ATOMIC_ID.match(atomic_id):
            errors.append(f"invalid atomic capability ID: {atomic_id}")
        if domain_id not in domains_by_id:
            errors.append(f"{atomic_id}: unresolved capability domain: {domain_id}")
        if owner_skill_id not in skills_by_id:
            errors.append(f"{atomic_id}: unresolved owner skill ID: {owner_skill_id}")
        if not NAME.match(atomic.get("name", "")):
            errors.append(f"invalid atomic capability name: {atomic.get('name', '')}")
        dependencies = atomic.get("dependencies", {})
        if not isinstance(dependencies, dict):
            errors.append(f"{atomic_id}: dependencies must be an object")
            continue
        for kind in ("mandatory", "optional"):
            refs = dependencies.get(kind, [])
            if not isinstance(refs, list):
                errors.append(f"{atomic_id}: {kind} dependencies must be a list")
                continue
            for ref in refs:
                if ref not in atomic_by_id:
                    errors.append(f"{atomic_id}: unresolved {kind} dependency: {ref}")

    dependency_graph: dict[str, list[str]] = {}
    for atomic in atomic_capabilities:
        if not isinstance(atomic, dict) or not atomic.get("id"):
            continue
        dependencies = atomic.get("dependencies", {})
        refs: list[str] = []
        if isinstance(dependencies, dict):
            refs.extend(dependencies.get("mandatory", []))
            refs.extend(dependencies.get("optional", []))
        dependency_graph[atomic["id"]] = [ref for ref in refs if ref in atomic_by_id]

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node: str, trail: list[str]) -> None:
        if node in visiting:
            errors.append(f"atomic capability dependency cycle: {' -> '.join(trail + [node])}")
            return
        if node in visited:
            return
        visiting.add(node)
        for child in dependency_graph.get(node, []):
            visit(child, trail + [node])
        visiting.remove(node)
        visited.add(node)

    for node in dependency_graph:
        visit(node, [])

    owners_seen: set[str] = set()
    for skill in skills:
        if not isinstance(skill, dict):
            errors.append("skills.json: every skill must be an object")
            continue
        skill_id = skill.get("id", "")
        name = skill.get("name", "")
        relative_path = skill.get("path", "")
        owned_atomic_ids = skill.get("ownedAtomicCapabilityIds", [])
        if not SKILL_ID.match(skill_id):
            errors.append(f"invalid stable skill ID: {skill_id}")
        if not NAME.match(name):
            errors.append(f"invalid skill name: {name}")
        if skill_id == name:
            errors.append(f"{skill_id}: skill ID and skill name must remain distinct fields")
        if not isinstance(owned_atomic_ids, list) or not owned_atomic_ids:
            errors.append(f"{skill_id}: ownedAtomicCapabilityIds must be a non-empty list")
            owned_atomic_ids = []
        for atomic_id in owned_atomic_ids:
            if atomic_id not in atomic_by_id:
                errors.append(f"{skill_id}: unresolved owned atomic capability: {atomic_id}")
            elif atomic_by_id[atomic_id].get("ownerSkillId") != skill_id:
                errors.append(f"{skill_id}: not canonical owner of {atomic_id}")
            owners_seen.add(atomic_id)
        path = (ROOT / relative_path).resolve()
        if ROOT not in path.parents or not path.is_file():
            errors.append(f"{skill_id}: missing or out-of-repository skill path: {relative_path}")
            continue
        try:
            fields = frontmatter(path)
        except (OSError, ValueError) as exc:
            errors.append(str(exc))
            continue
        if fields.get("name") != name:
            errors.append(f"{relative_path}: frontmatter name does not match registry")
        if not fields.get("description"):
            errors.append(f"{relative_path}: frontmatter description is empty")

    for atomic_id, atomic in atomic_by_id.items():
        if atomic_id not in owners_seen:
            errors.append(f"{atomic_id}: not indexed by its owner skill")

    case_ids = [case.get("id", "") for case in cases if isinstance(case, dict)]
    for case_id in duplicates(case_ids):
        errors.append(f"duplicate routing case ID: {case_id}")
    for case in cases:
        if not isinstance(case, dict):
            errors.append("routing-cases.json: every case must be an object")
            continue
        expected = case.get("expected", {})
        if not isinstance(expected, dict):
            errors.append(f"{case.get('id')}: expected must be an object")
            continue
        for skill_id in expected.get("skillIds", []):
            if skill_id not in skills_by_id:
                errors.append(f"{case.get('id')}: expected skill ID is not indexed: {skill_id}")
        for atomic_id in expected.get("selectedAtomicCapabilityIds", []):
            if atomic_id not in atomic_by_id:
                errors.append(f"{case.get('id')}: expected atomic capability is not indexed: {atomic_id}")

    return {
        "status": "passed" if not errors else "failed",
        "errors": errors,
        "capabilityDomainCount": len(domains),
        "atomicCapabilityCount": len(atomic_capabilities),
        "skillCount": len(skills),
        "routingCaseCount": len(cases),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit machine-readable output")
    args = parser.parse_args()
    result = validate()
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"Registry validation: {result['status']} ({result['capabilityDomainCount']} domains, {result['atomicCapabilityCount']} atomic capabilities, {result['skillCount']} skills, {result.get('routingCaseCount', 0)} cases)")
        for error in result["errors"]:
            print(f"- {error}")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
