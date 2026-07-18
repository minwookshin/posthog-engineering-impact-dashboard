export type Confidence = 'high' | 'medium'
export type EvidenceClass = 'observed' | 'verified_live' | 'public_launch' | 'foundation'

export interface Source {
  label: string
  url: string
}

export interface Initiative {
  id: string
  engineer: string
  title: string
  domain: string
  status: string
  outcomeTier: number
  scope: number
  score: number
  evidenceClass: EvidenceClass
  coverageTieBreak?: number
  coverageLabel?: string
  headlineMetric: string
  outcome: string
  activationEvidence: string
  causalEvidence: string
  scopeRationale: string
  caveat: string
  clusterRationale: string
  pullRequests: number[]
  sources: Source[]
}

export interface Engineer {
  engineer: string
  name: string
  avatarUrl: string
  profileUrl: string
  scoreVector: number[]
  evidenceVector: number[]
  primaryCoverageTieBreak: number
  primaryCoverageLabel: string
  confidence: Confidence
  initiatives: Initiative[]
  activityContext: {
    mergedPullRequests: number
    publishedChangelogEntries: number
    note: string
  }
  rank: number
}

export interface DashboardData {
  generatedAt: string
  repository: string
  window: {
    start: string
    end: string
    inclusiveDays: number
  }
  dataAudit: {
    repository: string
    grain: string
    startDate: string
    endDate: string
    dateCountInclusive: number
    rowCount: number
    humanPullRequestCount: number
    botOrUnknownPullRequestCount: number
    minMergedDate: string
    maxMergedDate: string
    duplicatePrNumbers: number
    outOfRangePrCount: number
    nullAuthorCount: number
    windowReconciles: boolean
    changelogEntryCount: number
    changelogJoinedPrCount: number
    changelogUniquePrCount: number
    missingChangelogPrNumbers: number[]
    missingChangelogExplanation: string
  }
  rankingRule: {
    summary: string
    initiativeScore: string
    outcomeTiers: Record<string, string>
    scope: Record<string, string>
    evidenceOrder: string[]
    attribution: string
    tieBreak: string
  }
  engineers: Engineer[]
  nearCutoff: Array<{
    engineer: string
    portfolio: number[]
    reason: string
    source: string
  }>
  sensitivity: Array<{
    test: string
    result: string
    why: string
  }>
  limitations: string[]
}
