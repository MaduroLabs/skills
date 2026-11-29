#!/usr/bin/env python3
"""Materialize generated skill-local knowledge references from canonical resources."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
INDEX_PATH = ROOT / "registry" / "knowledge.json"


def load_index() -> dict[str, Any]:
    with INDEX_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def parse_binding(value: str) -> tuple[str, str]:
    if "=" not in value:
        raise ValueError(f"binding must be skill-name=resource-id: {value}")
    skill_name, resource_id = value.split("=", 1)
    if not skill_name or not resource_id or "/" in skill_name or ".." in skill_name:
        raise ValueError(f"invalid binding: {value}")
    return skill_name, resource_id


def generate(output_root: Path, bindings: list[str]) -> dict[str, Any]:
    index = load_index()
    resources = {resource["id"]: resource for resource in index.get("resources", [])}
    generated: list[dict[str, Any]] = []
    manifests: dict[str, list[dict[str, Any]]] = {}
    for binding in bindings:
        skill_name, resource_id = parse_binding(binding)
        if resource_id not in resources:
            raise ValueError(f"unknown canonical resource: {resource_id}")
        resource = resources[resource_id]
        source_relative = resource["resourceRefs"][0]
        source_path = (ROOT / source_relative).resolve()
        if ROOT not in source_path.parents or not source_path.is_file():
            raise ValueError(f"missing canonical resource: {source_relative}")
        source_text = source_path.read_text(encoding="utf-8")
        source_digest = hashlib.sha256(source_text.encode("utf-8")).hexdigest()
        target_dir = output_root / ".agents" / "skills" / skill_name / "references" / "generated"
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / f"{resource_id}.md"
        generated_text = (
            f"<!-- GENERATED FROM CANONICAL RESOURCE: {resource_id} -->\n"
            f"<!-- SOURCE: {source_relative} -->\n"
            f"<!-- SOURCE SHA256: {source_digest} -->\n\n"
            + source_text
        )
        target_path.write_text(generated_text, encoding="utf-8")
        entry = {
            "resourceId": resource_id,
            "generatedPath": str(target_path.relative_to(output_root)),
            "sourcePath": source_relative,
            "sourceVersion": resource["version"],
            "sourceSha256": source_digest,
            "generatedBytes": target_path.stat().st_size,
        }
        manifests.setdefault(skill_name, []).append(entry)
        generated.append(entry)
    for skill_name, entries in manifests.items():
        manifest_path = output_root / ".agents" / "skills" / skill_name / "references" / "generated" / "MANIFEST.json"
        manifest_path.write_text(json.dumps({"generatedFrom": "registry/knowledge.json", "entries": entries}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"status": "passed", "outputRoot": str(output_root), "generated": generated, "manifestSkills": sorted(manifests)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--binding", action="append", required=True, help="skill-name=resource-id; repeatable")
    args = parser.parse_args()
    try:
        result = generate(Path(args.output_root).resolve(), args.binding)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}))
        return 1
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
