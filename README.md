# PostHog Engineering Impact Dashboard

[View live dashboard](https://posthog-impact-dashboard-beryl.vercel.app)

An evidence-backed ranking of the five most impactful PostHog engineers
across 11,351 pull requests merged from April 19 to July 18, 2026.

![Dashboard preview](./docs/dashboard-preview.png)

## Why this approach

- PR count, commit count, lines changed, reviews, and changelog volume do not affect rank.
- Related implementation, rollout, observability, and cleanup PRs are grouped into one initiative.
- Each initiative is judged by activation, outcome, scope, and the strength of its public evidence.
- Engineers are compared by their strongest initiative, then second, then third, rather than by an accumulated activity score.

## How to read the ranking

- **Live** means the initiative reached a production or public user path. Deployment proves activation, not success.
- **Limited** means the work remained shadow-only, default-off, local, or publicly incomplete; its score is capped at 1.
- **Foundation** means useful groundwork exists, but public evidence does not prove a fully activated outcome.
- **Outcome** is scored from 0 to 3: insufficient evidence, foundation, verified live result, or measured production outcome.
- **Scope** is scored from 1 to 3: local surface, one product or subsystem, or a shared critical path.
- Exact portfolio ties are resolved by evidence class and then quantified production coverage, never by activity volume.

[Read the full methodology](./docs/methodology.md).

## Data completeness

- 91 inclusive days and 11,351 unique merged PRs
- 0 duplicate PR numbers, 0 missing authors, and 0 out-of-range merges
- Changelog posts, deployment records, and incident or postmortem evidence were cross-checked where publicly available
- 89 of 92 changelog-linked PRs joined the window
- The three non-joins are handled as context only: PR #1950 is from 2020; PRs #54941 and #54970 merged two days before the window

## Run locally

```bash
npm install
npm run dev
```

## Reproduce the analysis

Python 3.12+, Node.js 22+, and an authenticated GitHub CLI are required.

```bash
gh auth status
python scripts/fetch_github.py
python scripts/analyze_snapshot.py
```

The second script writes the quality report and rebuilds `public/data/dashboard_data.json`. Run the complete pipeline with one command:

```bash
npm run reproduce
```

## Verify

```bash
npm run build
npm run smoke
```

## Limitations

- Only publicly available GitHub and PostHog evidence is used.
- Private customer metrics, revenue, internal collaboration, mentoring, planning, and work in other repositories are not observable.
- This is a publicly verifiable impact ranking, not an individual performance evaluation.
