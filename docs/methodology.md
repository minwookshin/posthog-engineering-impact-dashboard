# Methodology

## Definition of impact

Impact is a shipped change with a credible causal link to a meaningful outcome. The unit is an initiative, not a pull request or an engineer's total activity.

Related implementation, rollout, observability, migration, and cleanup PRs are clustered into one initiative when they contribute to the same outcome. This prevents a multi-PR rollout from receiving more credit than an equally important one-PR change.

## Activation gate

An initiative must reach a production or public user path before it can receive live-outcome credit.

| State | Meaning |
| --- | --- |
| Observed | A quantified production outcome is public and causally linked to the initiative. |
| Verified live | Deployment or launch is verified, but no reliable post-rollout delta is public. |
| Public launch | A user-facing capability launched publicly without measured adoption or outcome evidence. |
| Foundation | Work is local, limited, shadow-only, default-off, or otherwise not fully activated in public evidence. |

A deployment proves activation, not success. Only observed post-rollout evidence earns the highest outcome tier.

## Initiative score

`Initiative score = Outcome tier × Scope`

### Outcome tier

| Tier | Criterion |
| --- | --- |
| 3 | Quantified production outcome with a credible causal link |
| 2 | Material verified-live outcome or preventive control |
| 1 | Foundation or limited progress |
| 0 | Insufficient public evidence |

### Scope

| Score | Criterion |
| --- | --- |
| 3 | Cross-product, shared critical path, or many customer teams |
| 2 | One product or subsystem |
| 1 | Local surface |

## Ranking rule

Each engineer is represented by their three strongest initiatives. Portfolios are compared lexicographically:

1. Compare the strongest initiative.
2. If tied, compare the second initiative.
3. If still tied, compare the third initiative.
4. For an exact portfolio tie, compare evidence class.
5. If still tied, use explicitly quantified production coverage.

PR count, commit count, review count, lines changed, and changelog count never break a tie.

## Attribution

The PR author receives lead attribution. Builder or multiplier credit is added only when public evidence identifies a distinct causal contribution. The model does not infer invisible collaboration from activity counts.

## Completeness and validation

- Window: April 19 through July 18, 2026, inclusive
- Grain: one unique merged pull request
- Rows: 11,351
- Duplicate PR numbers: 0
- Missing authors: 0
- Out-of-range merges: 0
- Collection: 24 bounded GitHub search windows to stay below the 1,000-result API ceiling
- Cross-checks: changelog entries, deployment comments, rollout evidence, and public incident or postmortem context where available

Of 92 unique changelog-linked PRs, 89 join the analysis window. PR #1950 is from 2020, while PRs #54941 and #54970 merged two days before the window. They are retained as contextual references but excluded from the 11,351-row snapshot and all activity counts.

## Judgment boundary

`data/processed/initiatives.json` is the curated judgment layer. Candidate discovery heuristics only narrow the audit set and never enter the impact score. `data/processed/quality_report.json` records the completeness checks. The dashboard consumes the committed artifact at `public/data/dashboard_data.json`.
