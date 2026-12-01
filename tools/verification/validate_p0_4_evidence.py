#!/usr/bin/env python3
"""Validate the small P0.4 evidence manifest against the fixture tree."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_record(root: Path, relative_path: str) -> dict[str, Any]:
    path = root / relative_path
    return {"path": relative_path, "sha256": sha256_file(path), "bytes": path.stat().st_size}


def manifest_records(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    fixture = manifest.get("fixture", {})
    records: list[dict[str, Any]] = []
    for group in ("sourceFiles", "configurationFiles", "contractFiles"):
        records.extend(fixture.get(group, []))
    records.extend(manifest.get("artifacts", []))
    return records


def tree_digest(records: list[dict[str, Any]]) -> str:
    lines = [
        f"{record['path']}\0{record['sha256']}\0{record['bytes']}"
        for record in sorted(records, key=lambda item: item["path"])
    ]
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def validate_manifest(root: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    records = manifest_records(manifest)
    seen: set[str] = set()
    for record in records:
        relative_path = record.get("path")
        if not isinstance(relative_path, str) or not relative_path:
            errors.append("record has no valid path")
            continue
        if relative_path in seen:
            errors.append(f"duplicate record: {relative_path}")
        seen.add(relative_path)
        path = root / relative_path
        if not path.is_file():
            errors.append(f"missing evidence file: {relative_path}")
            continue
        actual_bytes = path.stat().st_size
        actual_sha = sha256_file(path)
        if record.get("bytes") != actual_bytes:
            errors.append(f"byte count mismatch: {relative_path}")
        if record.get("sha256") != actual_sha:
            errors.append(f"sha256 mismatch: {relative_path}")

    expected_digest = manifest.get("fixture", {}).get("applicationTreeDigest")
    actual_digest = tree_digest(records)
    if expected_digest != actual_digest:
        errors.append("applicationTreeDigest mismatch")
    return {
        "status": "passed" if not errors else "failed",
        "errors": errors,
        "applicationTreeDigest": actual_digest,
    }


def refresh_manifest(root: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    fixture = manifest.setdefault("fixture", {})
    for group in ("sourceFiles", "configurationFiles", "contractFiles"):
        fixture[group] = [file_record(root, record["path"]) for record in fixture.get(group, [])]
    refreshed_artifacts = []
    for record in manifest.get("artifacts", []):
        refreshed = file_record(root, record["path"])
        refreshed.update({key: value for key, value in record.items() if key not in {"path", "sha256", "bytes"}})
        refreshed_artifacts.append(refreshed)
    manifest["artifacts"] = refreshed_artifacts
    fixture["applicationTreeDigest"] = tree_digest(manifest_records(manifest))
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    if args.refresh:
        manifest = refresh_manifest(args.root, manifest)
        args.manifest.write_text(json.dumps(manifest, indent=2) + "\n")
    result = validate_manifest(args.root, manifest)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
