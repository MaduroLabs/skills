#!/usr/bin/env python3
"""Filter and lexically retrieve canonical P0.2 knowledge resources."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
INDEX_PATH = ROOT / "registry" / "knowledge.json"
STOP_WORDS = {"a", "an", "and", "for", "in", "of", "on", "or", "the", "to", "with"}


def read_index() -> dict[str, Any]:
    with INDEX_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def tokens(value: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", value.lower()) if token not in STOP_WORDS and len(token) > 1}


def resource_text(resource: dict[str, Any]) -> str:
    applicability = resource.get("applicability", {})
    return " ".join(
        [
            resource.get("id", ""),
            resource.get("kind", ""),
            resource.get("title", ""),
            resource.get("summary", ""),
            " ".join(resource.get("keywords", [])),
            " ".join(applicability.get("include", [])),
            " ".join(applicability.get("exclude", [])),
        ]
    )


def score(resource: dict[str, Any], query_tokens: set[str]) -> int:
    if not query_tokens:
        return 0
    title_tokens = tokens(f"{resource.get('id', '')} {resource.get('title', '')}")
    keyword_tokens = tokens(" ".join(resource.get("keywords", [])))
    summary_tokens = tokens(resource.get("summary", ""))
    applicability = resource.get("applicability", {})
    applicability_tokens = tokens(" ".join(applicability.get("include", [])))
    return (
        len(query_tokens.intersection(title_tokens)) * 6
        + len(query_tokens.intersection(keyword_tokens)) * 4
        + len(query_tokens.intersection(applicability_tokens)) * 3
        + len(query_tokens.intersection(summary_tokens))
    )


def resolve_resource_path(relative_path: str) -> Path:
    path = (ROOT / relative_path).resolve()
    if ROOT not in path.parents or not path.is_file():
        raise ValueError(f"resource path is missing or outside repository: {relative_path}")
    return path


def retrieve(query: str, kind: str | None, resource_id: str | None, tag: str | None, max_results: int, load_content: bool) -> dict[str, Any]:
    index = read_index()
    resources = index.get("resources", [])
    query_tokens = tokens(query)
    normalized_tag = tag.lower() if tag else None
    candidates: list[dict[str, Any]] = []
    for resource in resources:
        if kind and resource.get("kind") != kind:
            continue
        if resource_id and resource.get("id") != resource_id:
            continue
        if normalized_tag:
            searchable = tokens(resource_text(resource))
            if normalized_tag not in searchable:
                continue
        candidates.append(resource)
    ranked = sorted((resource for resource in candidates if score(resource, query_tokens) > 0), key=lambda resource: (-score(resource, query_tokens), resource["id"]))
    selected = ranked[:max(0, max_results)]
    access_log: list[dict[str, Any]] = [
        {"path": "registry/knowledge.json", "phase": "metadata-index", "bytes": INDEX_PATH.stat().st_size}
    ]
    selected_output: list[dict[str, Any]] = []
    content_output: list[dict[str, Any]] = []
    for resource in selected:
        path = resolve_resource_path(resource["resourceRefs"][0])
        record = {
            "id": resource["id"],
            "kind": resource["kind"],
            "title": resource["title"],
            "version": resource["version"],
            "maturity": resource["maturity"],
            "score": score(resource, query_tokens),
            "path": resource["resourceRefs"][0],
            "bytes": path.stat().st_size,
            "provenance": resource["provenance"],
        }
        selected_output.append(record)
        if load_content:
            text = path.read_text(encoding="utf-8")
            access_log.append({"path": resource["resourceRefs"][0], "phase": "selected-content", "bytes": len(text.encode("utf-8"))})
            content_output.append({"id": resource["id"], "path": resource["resourceRefs"][0], "text": text})
    return {
        "query": query,
        "filters": {"kind": kind, "resourceId": resource_id, "tag": tag},
        "indexId": index.get("indexId"),
        "indexVersion": index.get("version"),
        "strategy": index.get("retrieval", {}).get("strategy"),
        "selected": selected_output,
        "content": content_output,
        "accessLog": access_log,
        "metadataFilesAccessed": 1,
        "contentFilesAccessed": len(content_output),
        "totalFilesAccessed": len(access_log),
        "totalBytesAccessed": sum(item["bytes"] for item in access_log),
        "notLoaded": [resource["id"] for resource in resources if resource not in selected],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", required=True)
    parser.add_argument("--kind", choices=["design-pack", "product-archetype", "technology-pack", "anti-pattern-reference"])
    parser.add_argument("--resource-id")
    parser.add_argument("--tag")
    parser.add_argument("--max-results", type=int, default=3)
    parser.add_argument("--load-content", action="store_true")
    args = parser.parse_args()
    if args.max_results < 1:
        parser.error("--max-results must be positive")
    try:
        result = retrieve(args.query, args.kind, args.resource_id, args.tag, args.max_results, args.load_content)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}))
        return 1
    result["status"] = "passed" if result["selected"] else "no-match"
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
