import { useEffect, useMemo, useState } from 'react'
import {
  ArrowUpRight,
  CaretDown,
  CaretRight,
  ChartLine,
  Check,
  Database,
  GitPullRequest,
  SlidersHorizontal,
  Warning,
  X,
} from '@phosphor-icons/react'
import type { DashboardData, Engineer, EvidenceClass, Initiative } from './types'

type DialogView = 'method' | 'audit' | null

const evidenceLabels: Record<EvidenceClass, string> = {
  observed: 'Observed outcome',
  verified_live: 'Verified live',
  public_launch: 'Public launch',
  foundation: 'Foundation',
}

const formatNumber = new Intl.NumberFormat('en-US')

function Avatar({ engineer, size }: { engineer: Engineer; size: 28 | 36 }) {
  const initials = engineer.name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0])
    .join('')
    .toUpperCase()

  return (
    <span className="avatar" style={{ width: size, height: size }} aria-hidden="true">
      <span>{initials}</span>
      <img
        src={engineer.avatarUrl}
        alt=""
        width={size}
        height={size}
        referrerPolicy="no-referrer"
        onError={(event) => { event.currentTarget.style.display = 'none' }}
      />
    </span>
  )
}

function Portfolio({ values }: { values: number[] }) {
  return (
    <span className="portfolio" aria-label={`Impact portfolio ${values.join(', ')}`}>
      {values.map((value, index) => <span key={`${value}-${index}`}>{value}</span>)}
    </span>
  )
}

function Confidence({ value }: { value: Engineer['confidence'] }) {
  return (
    <span className={`confidence confidence-${value}`}>
      <i aria-hidden="true" />
      {value === 'high' ? 'High' : 'Medium'}
    </span>
  )
}

function RankingTable({
  engineers,
  selectedEngineer,
  onSelect,
}: {
  engineers: Engineer[]
  selectedEngineer: Engineer
  onSelect: (engineer: Engineer) => void
}) {
  return (
    <section className="ranking-pane" aria-labelledby="ranking-heading">
      <div className="pane-header">
        <div>
          <h2 id="ranking-heading">Top five engineers</h2>
          <p>Ranked by strongest verified initiative portfolio</p>
        </div>
        <span>5 results</span>
      </div>

      <div className="ranking-table" aria-label="Top five engineers by verified impact">
        <div className="ranking-header" aria-hidden="true">
          <span>Engineer</span>
          <span>Strongest outcome</span>
          <span>Portfolio</span>
          <span>Confidence</span>
        </div>
        <div className="ranking-body">
          {engineers.map((engineer) => {
            const primary = engineer.initiatives[0]
            const selected = engineer.engineer === selectedEngineer.engineer

            return (
              <button
                key={engineer.engineer}
                className={`ranking-row ${selected ? 'is-selected' : ''}`}
                type="button"
                aria-pressed={selected}
                aria-label={`Rank ${engineer.rank}, ${engineer.name}. Strongest evidence: ${primary.headlineMetric}. Portfolio ${engineer.scoreVector.join(', ')}.`}
                onClick={() => onSelect(engineer)}
              >
                <span className="engineer-cell">
                  <span className="rank-number">{engineer.rank}</span>
                  <Avatar engineer={engineer} size={28} />
                  <span className="engineer-name">
                    <strong>{engineer.name}</strong>
                    <small>@{engineer.engineer}</small>
                  </span>
                </span>
                <span className="outcome-cell">
                  <strong>{primary.headlineMetric}</strong>
                  <small>{primary.title}</small>
                </span>
                <Portfolio values={engineer.scoreVector} />
                <span className="confidence-cell">
                  <Confidence value={engineer.confidence} />
                  <CaretRight size={13} aria-hidden="true" />
                </span>
              </button>
            )
          })}
        </div>
      </div>

    </section>
  )
}

function DetailPanel({
  engineer,
  initiative,
  onSelectInitiative,
}: {
  engineer: Engineer
  initiative: Initiative
  onSelectInitiative: (initiative: Initiative) => void
}) {
  return (
    <aside className="detail-pane" aria-labelledby="detail-heading">
      <div className="detail-toolbar">
        <div className="detail-person">
          <Avatar engineer={engineer} size={36} />
          <div>
            <span>Rank {engineer.rank}</span>
            <h2 id="detail-heading">{engineer.name}</h2>
          </div>
        </div>
        <a href={engineer.profileUrl} target="_blank" rel="noreferrer">
          GitHub
          <ArrowUpRight size={13} />
        </a>
      </div>

      <div className="detail-scroll" key={`${engineer.engineer}-${initiative.id}`}>
        <div className="initiative-meta">
          <span className={`evidence-status evidence-${initiative.evidenceClass}`}>
            <i aria-hidden="true" />
            {evidenceLabels[initiative.evidenceClass]}
          </span>
          <span>{initiative.domain}</span>
          <span>{initiative.status}</span>
        </div>

        <section className="initiative-summary" aria-labelledby="initiative-title">
          <p className="metric">{initiative.headlineMetric}</p>
          <h3 id="initiative-title">{initiative.title}</h3>
          <p>{initiative.outcome}</p>
        </section>

        <div className="score-line" aria-label={`Outcome tier ${initiative.outcomeTier} times scope ${initiative.scope} equals ${initiative.score}`}>
          <span>Outcome tier <strong>{initiative.outcomeTier}</strong></span>
          <span aria-hidden="true">×</span>
          <span>Scope <strong>{initiative.scope}</strong></span>
          <span aria-hidden="true">=</span>
          <span>Initiative <strong>{initiative.score}</strong></span>
        </div>

        <section className="detail-section" aria-labelledby="evidence-heading">
          <h3 id="evidence-heading">Why it counts</h3>
          <dl className="evidence-list">
            <div>
              <dt>Activation</dt>
              <dd>{initiative.activationEvidence}</dd>
            </div>
            <div>
              <dt>Causal link</dt>
              <dd>{initiative.causalEvidence}</dd>
            </div>
            <div>
              <dt>Scope</dt>
              <dd>{initiative.scopeRationale}</dd>
            </div>
          </dl>
        </section>

        <div className="caveat-callout">
          <Warning size={14} />
          <div>
            <strong>Public evidence limit</strong>
            <p>{initiative.caveat}</p>
          </div>
        </div>

        <section className="detail-section" aria-labelledby="source-heading">
          <div className="section-title-row">
            <h3 id="source-heading">Evidence trail</h3>
            <span>{initiative.sources.length} sources</span>
          </div>
          <div className="source-links">
            {initiative.sources.map((source) => (
              <a key={source.url} href={source.url} target="_blank" rel="noreferrer">
                <GitPullRequest size={14} />
                <span>{source.label}</span>
                <ArrowUpRight size={13} />
              </a>
            ))}
          </div>
        </section>

        <section className="detail-section portfolio-section" aria-labelledby="portfolio-heading">
          <div className="section-title-row">
            <h3 id="portfolio-heading">Initiative portfolio</h3>
            <Portfolio values={engineer.scoreVector} />
          </div>
          <div className="initiative-list">
            {engineer.initiatives.map((item, index) => (
              <button
                key={item.id}
                type="button"
                className={item.id === initiative.id ? 'is-active' : ''}
                onClick={() => onSelectInitiative(item)}
              >
                <span className="initiative-index">0{index + 1}</span>
                <span>
                  <strong>{item.headlineMetric}</strong>
                  <small>{item.title}</small>
                </span>
                <span className="initiative-score">{item.outcomeTier} × {item.scope} = {item.score}</span>
              </button>
            ))}
          </div>
        </section>

        <details className="activity-context">
          <summary>Activity audit context</summary>
          <p>
            {formatNumber.format(engineer.activityContext.mergedPullRequests)} merged PRs and {engineer.activityContext.publishedChangelogEntries} published changelog entries were found. These values do not enter the rank.
          </p>
        </details>
      </div>
    </aside>
  )
}

function MethodDialog({ data, onClose }: { data: DashboardData; onClose: () => void }) {
  return (
    <div className="dialog-backdrop" role="presentation" onMouseDown={onClose}>
      <section className="dialog" role="dialog" aria-modal="true" aria-labelledby="method-title" onMouseDown={(event) => event.stopPropagation()}>
        <div className="dialog-header">
          <div>
            <span>Methodology</span>
            <h2 id="method-title">How the ranking works</h2>
          </div>
          <button className="icon-button" type="button" onClick={onClose} aria-label="Close methodology">
            <X size={15} />
          </button>
        </div>

        <p className="dialog-lede">The unit is a shipped initiative, not a PR. Every initiative must pass an activation gate before its outcome and reach are scored.</p>

        <ol className="method-steps">
          <li>
            <span>01</span>
            <div>
              <strong>Cluster work into outcomes</strong>
              <p>Implementation, rollout, observability, and cleanup PRs for one causal result count once.</p>
            </div>
          </li>
          <li>
            <span>02</span>
            <div>
              <strong>Score evidence and scope</strong>
              <p>Initiative score = Outcome tier × Scope. Production deployment proves activation; measured change proves outcome.</p>
            </div>
          </li>
          <li>
            <span>03</span>
            <div>
              <strong>Compare portfolios lexicographically</strong>
              <p>Compare the strongest initiative first, then the second, then the third. There is no volume-based total.</p>
            </div>
          </li>
        </ol>

        <div className="method-grid">
          <div>
            <h3>Outcome tier</h3>
            {Object.entries(data.rankingRule.outcomeTiers).reverse().map(([score, label]) => (
              <div className="rubric-row" key={score}>
                <span>{score}</span>
                <p>{label}</p>
              </div>
            ))}
          </div>
          <div>
            <h3>Scope</h3>
            {Object.entries(data.rankingRule.scope).reverse().map(([score, label]) => (
              <div className="rubric-row" key={score}>
                <span>{score}</span>
                <p>{label}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="not-counted">
          <strong>Explicitly excluded from rank</strong>
          <p>PR count · Commit count · Review count · Lines changed · Changelog count</p>
        </div>
      </section>
    </div>
  )
}

function AuditDialog({ data, onClose }: { data: DashboardData; onClose: () => void }) {
  const audit = data.dataAudit

  return (
    <div className="dialog-backdrop" role="presentation" onMouseDown={onClose}>
      <section className="dialog dialog-wide" role="dialog" aria-modal="true" aria-labelledby="audit-title" onMouseDown={(event) => event.stopPropagation()}>
        <div className="dialog-header">
          <div>
            <span>Data audit</span>
            <h2 id="audit-title">Complete 90-day snapshot</h2>
          </div>
          <button className="icon-button" type="button" onClick={onClose} aria-label="Close data audit">
            <X size={15} />
          </button>
        </div>

        <div className="audit-status">
          <Check size={15} />
          <div>
            <strong>All collection windows reconcile</strong>
            <p>{formatNumber.format(audit.rowCount)} unique merged PRs from {audit.startDate} through {audit.endDate}, inclusive.</p>
          </div>
        </div>

        <div className="audit-grid">
          <div><span>Merged PRs</span><strong>{formatNumber.format(audit.rowCount)}</strong></div>
          <div><span>Human-authored</span><strong>{formatNumber.format(audit.humanPullRequestCount)}</strong></div>
          <div><span>Duplicate PRs</span><strong>{audit.duplicatePrNumbers}</strong></div>
          <div><span>Out of range</span><strong>{audit.outOfRangePrCount}</strong></div>
          <div><span>Missing authors</span><strong>{audit.nullAuthorCount}</strong></div>
          <div><span>Changelog joins</span><strong>{audit.changelogJoinedPrCount} / {audit.changelogUniquePrCount}</strong></div>
        </div>

        <div className="audit-section">
          <h3>Fast sensitivity checks</h3>
          <div className="sensitivity-list">
            {data.sensitivity.map((item) => (
              <div key={item.test}>
                <Check size={13} />
                <span>
                  <strong>{item.test}</strong>
                  <small>{item.result}. {item.why}</small>
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="audit-section">
          <h3>Just below the cutoff</h3>
          <div className="cutoff-list">
            {data.nearCutoff.map((item) => (
              <a key={item.engineer} href={item.source} target="_blank" rel="noreferrer">
                <span>
                  <strong>@{item.engineer}</strong>
                  <small>{item.reason}</small>
                </span>
                <Portfolio values={item.portfolio} />
              </a>
            ))}
          </div>
        </div>

        <div className="limitations">
          <Warning size={14} />
          <div>
            <strong>Interpretation boundary</strong>
            {data.limitations.map((limitation) => <p key={limitation}>{limitation}</p>)}
          </div>
        </div>
      </section>
    </div>
  )
}

function App() {
  const [data, setData] = useState<DashboardData | null>(null)
  const [dataError, setDataError] = useState(false)
  const [selectedEngineerId, setSelectedEngineerId] = useState('')
  const [selectedInitiativeId, setSelectedInitiativeId] = useState('')
  const [dialogView, setDialogView] = useState<DialogView>(null)

  const selectedEngineer = useMemo(
    () => data?.engineers.find((engineer) => engineer.engineer === selectedEngineerId) ?? data?.engineers[0],
    [data, selectedEngineerId],
  )
  const selectedInitiative = useMemo(
    () => selectedEngineer?.initiatives.find((initiative) => initiative.id === selectedInitiativeId) ?? selectedEngineer?.initiatives[0],
    [selectedEngineer, selectedInitiativeId],
  )

  useEffect(() => {
    const controller = new AbortController()
    const dashboardDataUrl = import.meta.env.VITE_DASHBOARD_DATA_URL ?? '/data/dashboard_data.json'

    fetch(dashboardDataUrl, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error(`Dashboard data request failed: ${response.status}`)
        return response.json() as Promise<DashboardData>
      })
      .then((dashboardData) => {
        setData(dashboardData)
        setSelectedEngineerId(dashboardData.engineers[0]?.engineer ?? '')
        setSelectedInitiativeId(dashboardData.engineers[0]?.initiatives[0]?.id ?? '')
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === 'AbortError') return
        setDataError(true)
      })

    return () => controller.abort()
  }, [])

  useEffect(() => {
    if (!dialogView) return
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setDialogView(null)
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [dialogView])

  const selectEngineer = (engineer: Engineer) => {
    setSelectedEngineerId(engineer.engineer)
    setSelectedInitiativeId(engineer.initiatives[0].id)
  }

  if (dataError) {
    return (
      <main className="data-state" role="alert">
        <h1>Dashboard data unavailable</h1>
        <p>Refresh the page or verify that <code>/public/data/dashboard_data.json</code> exists.</p>
      </main>
    )
  }

  if (!data || !selectedEngineer || !selectedInitiative) {
    return <main className="data-state" aria-label="Loading dashboard data"><p>Loading impact data…</p></main>
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <button className="workspace-switcher" type="button" aria-label="PostHog workspace">
          <span>PostHog</span>
          <CaretDown size={12} />
        </button>

        <nav aria-label="Dashboard sections">
          <p>Workspace</p>
          <button className="nav-item is-active" type="button">
            <ChartLine size={15} />
            Impact ranking
          </button>
          <button className="nav-item" type="button" onClick={() => setDialogView('method')}>
            <SlidersHorizontal size={15} />
            Method
          </button>
          <button className="nav-item" type="button" onClick={() => setDialogView('audit')}>
            <Database size={15} />
            Data audit
          </button>
        </nav>

      </aside>

      <main>
        <header className="location-bar">
          <div className="breadcrumbs">
            <span>Engineering</span>
            <CaretRight size={11} />
            <strong>Impact</strong>
          </div>
          <div className="header-actions">
            <button type="button" onClick={() => setDialogView('method')}>
              <SlidersHorizontal size={14} />
              Method
            </button>
            <button type="button" onClick={() => setDialogView('audit')}>
              <Database size={14} />
              Data audit
            </button>
          </div>
        </header>

        <section className="view-header" aria-labelledby="page-title">
          <div>
            <h1 id="page-title">Engineering impact</h1>
            <p>Who changed outcomes, not just code?</p>
          </div>
          <div className="snapshot-meta" aria-label="Data quality summary">
            <span><strong>{formatNumber.format(data.dataAudit.rowCount)}</strong> merged PRs</span>
            <span><strong>{data.window.inclusiveDays}</strong> days</span>
            <button type="button" onClick={() => setDialogView('audit')}>
              <i aria-hidden="true" /> Reconciled
            </button>
          </div>
        </section>

        <div className="dashboard-split">
          <RankingTable engineers={data.engineers} selectedEngineer={selectedEngineer} onSelect={selectEngineer} />
          <DetailPanel
            engineer={selectedEngineer}
            initiative={selectedInitiative}
            onSelectInitiative={(initiative) => setSelectedInitiativeId(initiative.id)}
          />
        </div>

      </main>

      {dialogView === 'method' && <MethodDialog data={data} onClose={() => setDialogView(null)} />}
      {dialogView === 'audit' && <AuditDialog data={data} onClose={() => setDialogView(null)} />}
    </div>
  )
}

export default App
