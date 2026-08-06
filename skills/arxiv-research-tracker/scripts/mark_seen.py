#!/usr/bin/env python3
"""Commit fetched arXiv candidates to persistent state after a successful report."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    temporary.replace(path)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.report.is_file() or args.report.stat().st_size == 0:
        raise FileNotFoundError(f"A non-empty report is required: {args.report}")
    candidates = read_json(args.candidates, None)
    if not isinstance(candidates, dict) or not isinstance(candidates.get("papers"), list):
        raise ValueError("Candidate file has an unsupported schema")
    state = read_json(args.state, {"version": 1, "seen": {}})
    if not isinstance(state, dict):
        state = {"version": 1, "seen": {}}
    seen = state.setdefault("seen", {})
    processed_at = datetime.now(timezone.utc).isoformat()
    added = 0
    for paper in candidates["papers"]:
        paper_id = paper.get("id")
        if not paper_id:
            continue
        if paper_id not in seen:
            added += 1
        seen[paper_id] = {
            "processed_at": processed_at,
            "title": paper.get("title", ""),
            "report": str(args.report.resolve()),
        }
    state["version"] = 1
    state["updated_at"] = processed_at
    write_json(args.state, state)
    print(json.dumps({"added": added, "total_seen": len(seen)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
