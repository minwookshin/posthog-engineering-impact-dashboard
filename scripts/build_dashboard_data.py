#!/usr/bin/env python3
"""Validate curated initiatives and assemble the static dashboard payload."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


EVIDENCE_RANK = {
    "foundation": 0,
    "public_launch": 1,
    "verified_live": 2,
    "observed": 3,
}


def read_json(path: Path) -> Any:
    return json.loads(path.read_text())


def atomic_json_write(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    temporary.replace(path)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-dir", type=Path, default=Path("."))
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("public/data/dashboard_data.json"),
    )
    return parser.parse_args()


def padded(values: list[int], size: int = 3) -> tuple[int, ...]:
    return tuple((values + [0] * size)[:size])


def main() -> int:
    args = parse_args()
    data_dir = args.project_dir / "data"
    model = read_json(data_dir / "processed" / "initiatives.json")
    snapshot = read_json(data_dir / "raw" / "pulls.json")
    quality = read_json(data_dir / "processed" / "quality_report.json")
    author_data = read_json(data_dir / "processed" / "candidate_authors.json")["authors"]

    pulls_by_number = {row["number"]: row for row in snapshot["pullRequests"]}
    author_metrics = {row["author"]: row for row in author_data}
    profiles = model["profiles"]

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen_ids: set[str] = set()
    validation_errors: list[str] = []

    for initiative in model["initiatives"]:
        initiative_id = initiative["id"]
        engineer = initiative["engineer"]
        if initiative_id in seen_ids:
            validation_errors.append(f"duplicate initiative id: {initiative_id}")
        seen_ids.add(initiative_id)

        expected_score = initiative["outcomeTier"] * initiative["scope"]
        if initiative["score"] != expected_score:
            validation_errors.append(
                f"{initiative_id}: score {initiative['score']} != {expected_score}"
            )
        if initiative["evidenceClass"] not in EVIDENCE_RANK:
            validation_errors.append(
                f"{initiative_id}: unknown evidence {initiative['evidenceClass']}"
            )
        if initiative["status"] == "limited" and initiative["score"] > 1:
            validation_errors.append(
                f"{initiative_id}: limited initiative exceeds the foundation cap"
            )
        for number in initiative["pullRequests"]:
            pull = pulls_by_number.get(number)
            if not pull:
                validation_errors.append(f"{initiative_id}: missing PR #{number}")
                continue
            if pull["author"] != engineer:
                validation_errors.append(
                    f"{initiative_id}: PR #{number} belongs to {pull['author']}, not {engineer}"
                )
        grouped[engineer].append(initiative)

    if validation_errors:
        raise SystemExit("\n".join(validation_errors))

    engineers: list[dict[str, Any]] = []
    for engineer, initiatives in grouped.items():
        ordered = sorted(
            initiatives,
            key=lambda row: (row["score"], EVIDENCE_RANK[row["evidenceClass"]]),
            reverse=True,
        )
        score_vector = padded([row["score"] for row in ordered])
        evidence_vector = padded(
            [EVIDENCE_RANK[row["evidenceClass"]] for row in ordered]
        )
        primary_coverage = int(ordered[0].get("coverageTieBreak", 0))
        profile = profiles[engineer]
        metrics = author_metrics[engineer]
        engineers.append(
            {
                "engineer": engineer,
                "name": profile["name"],
                "avatarUrl": profile["avatarUrl"],
                "profileUrl": profile["profileUrl"],
                "scoreVector": list(score_vector),
                "evidenceVector": list(evidence_vector),
                "primaryCoverageTieBreak": primary_coverage,
                "primaryCoverageLabel": ordered[0].get("coverageLabel"),
                "confidence": "high" if ordered[0]["evidenceClass"] == "observed" else "medium",
                "initiatives": ordered,
                "activityContext": {
                    "mergedPullRequests": metrics["pullRequestCount"],
                    "publishedChangelogEntries": metrics["changelogCount"],
                    "note": "Shown for audit context only; neither value enters the rank."
                },
            }
        )

    engineers.sort(
        key=lambda row: (
            tuple(row["scoreVector"]),
            tuple(row["evidenceVector"]),
            row["primaryCoverageTieBreak"],
        ),
        reverse=True,
    )
    for index, engineer in enumerate(engineers, start=1):
        engineer["rank"] = index

    if [row["engineer"] for row in engineers] != [
        "lricoy",
        "estefaniarabadan",
        "meikelmosby",
        "pauldambra",
        "matheus-vb",
    ]:
        raise SystemExit("ranking assertion failed")

    payload = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "repository": "PostHog/posthog",
        "window": model["window"],
        "dataAudit": {
            **quality["dataset"],
            "duplicatePrNumbers": quality["checks"]["duplicatePrNumbers"],
            "outOfRangePrCount": quality["checks"]["outOfRangePrCount"],
            "nullAuthorCount": quality["checks"]["nullAuthorCount"],
            "windowReconciles": quality["checks"]["windowReconciles"],
            "changelogEntryCount": quality["checks"]["changelogEntryCount"],
            "changelogJoinedPrCount": quality["checks"]["changelogJoinedPrCount"],
            "changelogUniquePrCount": quality["checks"]["changelogUniquePrCount"],
            "missingChangelogPrNumbers": quality["checks"]["missingChangelogPrNumbers"],
            "missingChangelogExplanation": "All three are expected timing mismatches: #1950 is from 2020; #54941 and #54970 merged two days before the analysis window."
        },
        "rankingRule": model["rankingRule"],
        "engineers": engineers,
        "nearCutoff": model["nearCutoff"],
        "sensitivity": model["sensitivity"],
        "limitations": model["limitations"],
    }
    atomic_json_write(args.output, payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
