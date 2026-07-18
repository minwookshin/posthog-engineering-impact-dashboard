#!/usr/bin/env python3
"""Profile the 90-day snapshot and build a high-recall audit candidate set.

The heuristic score is only for candidate discovery. It is never used as the
engineer impact score shown in the dashboard.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterable


BOT_MARKERS = (
    "[bot]",
    "dependabot",
    "renovate",
    "posthog-bot",
    "github-actions",
)

SIGNALS: tuple[tuple[str, int, re.Pattern[str]], ...] = (
    (
        "incident_or_safety",
        5,
        re.compile(
            r"\b(incident|postmortem|outage|rollback|data loss|cross[- ]tenant|"
            r"isolation|security|vulnerab|bypass|fail[- ]closed|silently|corrupt|"
            r"blocked invocations?|integrity)\b",
            re.I,
        ),
    ),
    (
        "measured_performance",
        4,
        re.compile(
            r"\b(p50|p90|p95|p99|latency|throughput|memory|performance|faster|"
            r"speed(?:up)?|optim(?:ize|ization)|scal(?:e|ing)|cost reduction)\b",
            re.I,
        ),
    ),
    (
        "customer_evidence",
        3,
        re.compile(
            r"\b(customers?|organizations?|support ticket|requested|refund|"
            r"free tier|unblock(?:ed|ing)?|billing|revenue|conversion)\b",
            re.I,
        ),
    ),
    (
        "engineering_leverage",
        2,
        re.compile(
            r"\b(platform|framework|developer experience|devex|preview environment|"
            r"automation|mcp|migration|guardrail|ci|tooling)\b",
            re.I,
        ),
    ),
    (
        "foundation_only",
        -4,
        re.compile(
            r"\b(shadow[- ]only|shadow only|default[- ]off|gated off by default|"
            r"no[- ]op in production|no op in production|scaffold(?:ing)?|"
            r"still needed to ship|part of the staged rollout)\b",
            re.I,
        ),
    ),
)


def read_json(path: Path) -> Any:
    return json.loads(path.read_text())


def atomic_json_write(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    temporary.replace(path)


def percentile(values: list[int], quantile: float) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    index = min(len(ordered) - 1, math.ceil(quantile * len(ordered)) - 1)
    return ordered[index]


def is_bot(login: str | None) -> bool:
    if not login:
        return True
    lowered = login.lower()
    return any(marker in lowered for marker in BOT_MARKERS)


def flatten_leaf_windows(metadata: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    leaves: list[dict[str, Any]] = []
    for item in metadata:
        if item.get("split"):
            leaves.extend(flatten_leaf_windows(item["split"]))
        else:
            leaves.append(item)
    return leaves


def candidate_signal(pr: dict[str, Any], changelog_prs: set[int]) -> dict[str, Any]:
    text = f"{pr['title']}\n{pr.get('body') or ''}"
    reasons: list[str] = []
    score = 0
    for name, weight, pattern in SIGNALS:
        if pattern.search(text):
            score += weight
            reasons.append(name)

    in_changelog = pr["number"] in changelog_prs
    if in_changelog:
        score += 10
        reasons.append("published_changelog")

    return {
        "discoveryScore": score,
        "discoveryReasons": reasons,
        "inChangelog": in_changelog,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/processed"))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    snapshot = read_json(args.raw_dir / "pulls.json")
    changelog = read_json(args.raw_dir / "changelog.json")
    pulls = snapshot["pullRequests"]
    start = date.fromisoformat(snapshot["startDate"])
    end = date.fromisoformat(snapshot["endDate"])
    changelog_prs = {
        entry["prNumber"] for entry in changelog["entries"] if entry.get("prNumber")
    }

    numbers = [pr["number"] for pr in pulls]
    merge_dates = [datetime.fromisoformat(pr["mergedAt"].replace("Z", "+00:00")).date() for pr in pulls]
    daily_counts = Counter(merge_dates)
    author_null_count = sum(1 for pr in pulls if not pr.get("author"))
    human_pulls = [pr for pr in pulls if not is_bot(pr.get("author"))]
    bot_pulls = [pr for pr in pulls if is_bot(pr.get("author"))]
    leaf_windows = flatten_leaf_windows(snapshot["windows"])
    leaf_expected = sum(int(item["issueCount"]) for item in leaf_windows)
    leaf_fetched = sum(int(item["fetchedRows"]) for item in leaf_windows)

    joined_changelog = changelog_prs.intersection(numbers)
    missing_changelog = sorted(changelog_prs.difference(numbers))
    out_of_range = [
        pr["number"]
        for pr, merged_date in zip(pulls, merge_dates, strict=True)
        if merged_date < start or merged_date > end
    ]

    comments = [int(pr["commentCount"]) for pr in human_pulls]
    reviews = [int(pr["reviewCount"]) for pr in human_pulls]
    comment_p99 = percentile(comments, 0.99)
    review_p99 = percentile(reviews, 0.99)

    candidate_rows: list[dict[str, Any]] = []
    authors: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "pullRequestCount": 0,
            "changelogCount": 0,
            "candidateCount": 0,
            "candidateDiscoveryScores": [],
            "candidatePrNumbers": [],
        }
    )

    for pr in human_pulls:
        author = pr["author"]
        authors[author]["pullRequestCount"] += 1
        signal = candidate_signal(pr, changelog_prs)
        if signal["inChangelog"]:
            authors[author]["changelogCount"] += 1

        outlier_reason = None
        if pr["commentCount"] >= comment_p99:
            outlier_reason = "top_1pct_comments"
        if pr["reviewCount"] >= review_p99:
            outlier_reason = (
                f"{outlier_reason}+top_1pct_reviews"
                if outlier_reason
                else "top_1pct_reviews"
            )

        include = signal["inChangelog"] or signal["discoveryScore"] >= 4 or outlier_reason
        if not include:
            continue
        reasons = list(signal["discoveryReasons"])
        if outlier_reason:
            reasons.append(outlier_reason)
        row = {
            "number": pr["number"],
            "title": pr["title"],
            "url": pr["url"],
            "author": author,
            "mergedAt": pr["mergedAt"],
            "commentCount": pr["commentCount"],
            "reviewCount": pr["reviewCount"],
            "labels": pr["labels"],
            "discoveryScore": signal["discoveryScore"],
            "discoveryReasons": reasons,
            "inChangelog": signal["inChangelog"],
        }
        candidate_rows.append(row)
        authors[author]["candidateCount"] += 1
        authors[author]["candidateDiscoveryScores"].append(signal["discoveryScore"])
        authors[author]["candidatePrNumbers"].append(pr["number"])

    reviewer_counts = Counter(
        reviewer
        for entry in changelog["entries"]
        for reviewer in entry.get("reviewers") or []
        if not is_bot(reviewer)
    )

    author_rows: list[dict[str, Any]] = []
    for author, metrics in authors.items():
        top_scores = sorted(metrics.pop("candidateDiscoveryScores"), reverse=True)[:5]
        author_rows.append(
            {
                "author": author,
                **metrics,
                "topCandidateDiscoveryScores": top_scores,
                "changelogReviews": reviewer_counts.get(author, 0),
            }
        )

    candidate_rows.sort(
        key=lambda row: (
            -int(row["inChangelog"]),
            -row["discoveryScore"],
            -row["commentCount"],
            -row["reviewCount"],
            row["number"],
        )
    )
    author_rows.sort(
        key=lambda row: (
            -row["changelogCount"],
            -row["changelogReviews"],
            -row["candidateCount"],
            row["author"].lower(),
        )
    )

    quality_report = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "repository": snapshot["repository"],
            "grain": "one merged pull request",
            "startDate": snapshot["startDate"],
            "endDate": snapshot["endDate"],
            "dateCountInclusive": snapshot["dateCountInclusive"],
            "rowCount": len(pulls),
            "humanPullRequestCount": len(human_pulls),
            "botOrUnknownPullRequestCount": len(bot_pulls),
            "minMergedDate": min(merge_dates).isoformat() if merge_dates else None,
            "maxMergedDate": max(merge_dates).isoformat() if merge_dates else None,
        },
        "checks": {
            "uniquePrNumbers": len(set(numbers)),
            "duplicatePrNumbers": len(numbers) - len(set(numbers)),
            "rawDuplicateRows": snapshot["duplicateRowCount"],
            "outOfRangePrCount": len(out_of_range),
            "outOfRangePrNumbers": out_of_range[:20],
            "nullAuthorCount": author_null_count,
            "leafWindowCount": len(leaf_windows),
            "leafWindowIssueCountSum": leaf_expected,
            "leafWindowFetchedRowSum": leaf_fetched,
            "windowReconciles": leaf_expected == leaf_fetched == len(pulls),
            "changelogEntryCount": changelog["entryCount"],
            "changelogUniquePrCount": changelog["uniquePrCount"],
            "changelogJoinedPrCount": len(joined_changelog),
            "missingChangelogPrCount": len(missing_changelog),
            "missingChangelogPrNumbers": missing_changelog,
            "commentP99": comment_p99,
            "reviewP99": review_p99,
        },
        "dailyCounts": {
            day.isoformat(): daily_counts.get(day, 0)
            for day in (start.fromordinal(value) for value in range(start.toordinal(), end.toordinal() + 1))
        },
    }

    atomic_json_write(args.output_dir / "quality_report.json", quality_report)
    atomic_json_write(
        args.output_dir / "candidate_prs.json",
        {
            "note": "Discovery only; discoveryScore is never used for impact ranking.",
            "candidateCount": len(candidate_rows),
            "candidates": candidate_rows,
        },
    )
    atomic_json_write(
        args.output_dir / "candidate_authors.json",
        {
            "note": "Recall-oriented author list; not an impact ranking.",
            "authorCount": len(author_rows),
            "authors": author_rows,
        },
    )

    print(
        json.dumps(
            {
                "pullRequests": len(pulls),
                "humanPullRequests": len(human_pulls),
                "candidatePullRequests": len(candidate_rows),
                "candidateAuthors": len(author_rows),
                "windowReconciles": quality_report["checks"]["windowReconciles"],
                "changelogJoinCoverage": (
                    len(joined_changelog) / len(changelog_prs) if changelog_prs else 1
                ),
            },
            indent=2,
        )
    )

    project_dir = Path(__file__).resolve().parents[1]
    subprocess.run(
        [
            sys.executable,
            str(project_dir / "scripts" / "build_dashboard_data.py"),
            "--project-dir",
            str(project_dir),
            "--output",
            str(project_dir / "public" / "data" / "dashboard_data.json"),
        ],
        check=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
