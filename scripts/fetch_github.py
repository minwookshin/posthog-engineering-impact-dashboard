#!/usr/bin/env python3
"""Fetch a complete merged-PR snapshot for a bounded PostHog date window.

GitHub search is capped at 1,000 results per query. This fetcher starts with
four-day windows and automatically bisects any window that approaches the cap.
It uses the authenticated GitHub CLI so no token is persisted in project files.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any


REPOSITORY = "PostHog/posthog"
CHANGELOG_URL = "https://posthog.com/page-data/changelog/page-data.json"
SEARCH_SAFETY_LIMIT = 950

GRAPHQL_QUERY = r"""
query MergedPullRequests($searchQuery: String!, $cursor: String) {
  rateLimit {
    cost
    remaining
    resetAt
  }
  search(query: $searchQuery, type: ISSUE, first: 100, after: $cursor) {
    issueCount
    pageInfo {
      hasNextPage
      endCursor
    }
    nodes {
      ... on PullRequest {
        number
        title
        url
        body
        createdAt
        mergedAt
        updatedAt
        additions
        deletions
        changedFiles
        author {
          login
        }
        labels(first: 30) {
          nodes {
            name
          }
        }
        milestone {
          title
        }
        comments {
          totalCount
        }
        commits {
          totalCount
        }
        reviews {
          totalCount
        }
      }
    }
  }
}
"""


@dataclass(frozen=True)
class Window:
    start: date
    end: date

    @property
    def query(self) -> str:
        return (
            f"repo:{REPOSITORY} is:pr is:merged "
            f"merged:{self.start.isoformat()}..{self.end.isoformat()}"
        )

    @property
    def key(self) -> str:
        return f"{self.start.isoformat()}_{self.end.isoformat()}"


def run_graphql(search_query: str, cursor: str | None = None) -> dict[str, Any]:
    command = [
        "gh",
        "api",
        "graphql",
        "-f",
        f"query={GRAPHQL_QUERY}",
        "-F",
        f"searchQuery={search_query}",
    ]
    if cursor:
        command.extend(["-F", f"cursor={cursor}"])

    for attempt in range(1, 6):
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode == 0:
            return json.loads(result.stdout)
        if attempt == 5:
            raise RuntimeError(result.stderr.strip() or "GitHub GraphQL request failed")
        if "secondary rate limit" in result.stderr.lower():
            time.sleep(attempt * 60)
        else:
            time.sleep(attempt * 3)
    raise AssertionError("unreachable")


def split_window(window: Window) -> tuple[Window, Window]:
    if window.start == window.end:
        raise RuntimeError(
            f"Single-day query exceeded the GitHub search cap: {window.key}"
        )
    midpoint = window.start + (window.end - window.start) // 2
    return (
        Window(window.start, midpoint),
        Window(midpoint + timedelta(days=1), window.end),
    )


def fetch_window(window: Window) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    first_page = run_graphql(window.query)
    search = first_page["data"]["search"]
    issue_count = int(search["issueCount"])

    if issue_count >= SEARCH_SAFETY_LIMIT:
        left, right = split_window(window)
        left_rows, left_meta = fetch_window(left)
        right_rows, right_meta = fetch_window(right)
        return left_rows + right_rows, {
            "window": window.key,
            "issueCount": issue_count,
            "split": [left_meta, right_meta],
        }

    rows = [node for node in search["nodes"] if node]
    page_info = search["pageInfo"]
    pages = 1
    last_rate_limit = first_page["data"]["rateLimit"]

    while page_info["hasNextPage"]:
        response = run_graphql(window.query, page_info["endCursor"])
        search = response["data"]["search"]
        rows.extend(node for node in search["nodes"] if node)
        page_info = search["pageInfo"]
        last_rate_limit = response["data"]["rateLimit"]
        pages += 1

    return rows, {
        "window": window.key,
        "issueCount": issue_count,
        "fetchedRows": len(rows),
        "pages": pages,
        "rateLimit": last_rate_limit,
    }


def initial_windows(start: date, end: date, days: int = 4) -> list[Window]:
    windows: list[Window] = []
    cursor = start
    while cursor <= end:
        window_end = min(cursor + timedelta(days=days - 1), end)
        windows.append(Window(cursor, window_end))
        cursor = window_end + timedelta(days=1)
    return windows


def normalize_pull_request(pr: dict[str, Any]) -> dict[str, Any]:
    return {
        "number": pr["number"],
        "title": pr["title"],
        "url": pr["url"],
        "body": pr.get("body") or "",
        "author": (pr.get("author") or {}).get("login"),
        "createdAt": pr["createdAt"],
        "mergedAt": pr["mergedAt"],
        "updatedAt": pr["updatedAt"],
        "additions": pr["additions"],
        "deletions": pr["deletions"],
        "changedFiles": pr["changedFiles"],
        "commitCount": pr["commits"]["totalCount"],
        "commentCount": pr["comments"]["totalCount"],
        "labels": [node["name"] for node in pr["labels"]["nodes"]],
        "milestone": (pr.get("milestone") or {}).get("title"),
        "reviewCount": pr["reviews"]["totalCount"],
    }


def fetch_changelog(start: date, end: date) -> dict[str, Any]:
    with urllib.request.urlopen(CHANGELOG_URL, timeout=30) as response:
        source = json.load(response)

    nodes = source["result"]["data"]["allRoadmap"]["nodes"]
    entries: list[dict[str, Any]] = []
    for node in nodes:
        node_date = node.get("date")
        metadata = node.get("githubPRMetadata") or {}
        html_url = metadata.get("html_url") or ""
        if not node_date or not (start.isoformat() <= node_date <= end.isoformat()):
            continue
        if "/PostHog/posthog/" not in html_url:
            continue
        entries.append(
            {
                "date": node_date,
                "title": node.get("title"),
                "description": node.get("description"),
                "prNumber": metadata.get("number"),
                "prUrl": html_url,
                "author": (metadata.get("user") or {}).get("login"),
                "reviewers": [
                    reviewer.get("login")
                    for reviewer in metadata.get("reviewers") or []
                    if reviewer.get("login")
                ],
            }
        )

    return {
        "source": CHANGELOG_URL,
        "startDate": start.isoformat(),
        "endDate": end.isoformat(),
        "entryCount": len(entries),
        "uniquePrCount": len({entry["prNumber"] for entry in entries}),
        "entries": entries,
    }


def atomic_json_write(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    temporary.replace(path)


def fetch_cached_window(
    window: Window, cache_dir: Path
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    cache_path = cache_dir / f"{window.key}.json"
    if cache_path.exists():
        payload = json.loads(cache_path.read_text())
        metadata = payload["metadata"]
        metadata["cached"] = True
        return payload["rows"], metadata

    rows, metadata = fetch_window(window)
    atomic_json_write(cache_path, {"metadata": metadata, "rows": rows})
    return rows, metadata


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default="2026-04-19")
    parser.add_argument("--end", default="2026-07-18")
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw"))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    start = date.fromisoformat(args.start)
    end = date.fromisoformat(args.end)
    if end < start:
        raise ValueError("end date must not be before start date")

    all_rows: list[dict[str, Any]] = []
    window_metadata: list[dict[str, Any]] = []
    windows = initial_windows(start, end)
    cache_dir = args.output_dir / "windows"

    completed = 0
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = {
            executor.submit(fetch_cached_window, window, cache_dir): window
            for window in windows
        }
        for future in as_completed(futures):
            window = futures[future]
            rows, metadata = future.result()
            all_rows.extend(rows)
            window_metadata.append(metadata)
            completed += 1
            print(
                f"[{completed:02d}/{len(windows):02d}] fetched {window.key}: {len(rows)} PRs",
                file=sys.stderr,
                flush=True,
            )

    normalized = [normalize_pull_request(row) for row in all_rows]
    by_number = {row["number"]: row for row in normalized}
    pulls = sorted(by_number.values(), key=lambda row: (row["mergedAt"], row["number"]))
    fetched_at = datetime.now(timezone.utc).isoformat()

    snapshot = {
        "repository": REPOSITORY,
        "startDate": start.isoformat(),
        "endDate": end.isoformat(),
        "dateCountInclusive": (end - start).days + 1,
        "fetchedAt": fetched_at,
        "rawRowCount": len(normalized),
        "uniquePullRequestCount": len(pulls),
        "duplicateRowCount": len(normalized) - len(pulls),
        "windows": sorted(window_metadata, key=lambda item: item["window"]),
        "pullRequests": pulls,
    }
    changelog = fetch_changelog(start, end)
    changelog["fetchedAt"] = fetched_at

    atomic_json_write(args.output_dir / "pulls.json", snapshot)
    atomic_json_write(args.output_dir / "changelog.json", changelog)

    print(
        json.dumps(
            {
                "pullRequests": len(pulls),
                "duplicates": snapshot["duplicateRowCount"],
                "changelogEntries": changelog["entryCount"],
                "changelogUniquePrs": changelog["uniquePrCount"],
                "outputDir": str(args.output_dir),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
