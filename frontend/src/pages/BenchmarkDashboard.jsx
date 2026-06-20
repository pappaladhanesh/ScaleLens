import { useEffect, useState, useCallback } from 'react'
import Card from '../components/Card.jsx'
import KpiCard from '../components/KpiCard.jsx'
import { api } from '../api/client.js'
import { formatNumber } from '../utils/format.js'

// Colour thresholds for latency badges
function latencyColor(ms) {
  if (ms <= 100)  return 'var(--success)'
  if (ms <= 500)  return 'var(--warning)'
  return 'var(--error)'
}
function errorColor(pct) {
  if (pct < 1)   return 'var(--success)'
  if (pct < 5)   return 'var(--warning)'
  return 'var(--error)'
}
function priorityIcon(p) {
  if (p === 'critical') return '🔴'
  if (p === 'warning')  return '🟡'
  return '🔵'
}

// Trend arrow with colour
function Trend({ delta }) {
  if (delta === null || delta === undefined) return null
  const up   = delta > 0
  const color = up ? 'var(--error)' : 'var(--success)'
  return (
    <span className="mono-text" style={{ color, fontSize: '0.75rem', marginLeft: '0.4rem', fontWeight: 600 }}>
      {up ? '▲' : '▼'} {Math.abs(delta)}%
    </span>
  )
}

// Latency is bad when it goes up — so flip the colours for latency trends
function LatencyTrend({ delta }) {
  if (delta === null || delta === undefined) return null
  const bad   = delta > 0
  const color = bad ? 'var(--error)' : 'var(--success)'
  return (
    <span className="mono-text" style={{ color, fontSize: '0.75rem', marginLeft: '0.4rem', fontWeight: 600 }}>
      {bad ? '▲' : '▼'} {Math.abs(delta)}%
    </span>
  )
}

const SCENARIO_LABELS = {
  100:   '100 users — Smoke Test (10 spawn/s, 60 s)',
  1000:  '1 000 users — Load Test (50 spawn/s, 120 s)',
  10000: '10 000 users — Stress Test (200 spawn/s, 300 s)',
}

export default function BenchmarkDashboard() {
  const [data,       setData]       = useState(null)
  const [history,    setHistory]    = useState([])
  const [error,      setError]      = useState('')
  const [loading,    setLoading]    = useState(true)
  const [lastRefresh, setLastRefresh] = useState(null)
  const [reportLoading, setReportLoading] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [latest, hist] = await Promise.all([
        api.getBenchmarkLatest(),
        api.getBenchmarkHistory(10),
      ])
      setData(latest)
      setHistory(hist)
      setLastRefresh(new Date().toLocaleTimeString())
      setError('')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    load()
    // Auto-refresh every 30 s — Locust tests can take minutes.
    const id = setInterval(load, 30_000)
    return () => clearInterval(id)
  }, [load])

  const handleGenerateReport = async () => {
    if (!data?.latest) return
    setReportLoading(true)
    try {
      const res = await api.generateReport('benchmark', data.latest)
      if (res.success) {
        alert('Report generated successfully! Check the Reports Center to download it.')
      }
    } catch (err) {
      alert(`Failed to generate report: ${err.message}`)
    } finally {
      setReportLoading(false)
    }
  }

  const latest = data?.latest
  const trend  = data?.trend_vs_previous || {}
  const recs   = latest?.recommendations || []
  const perEp  = latest?.per_endpoint    || []
  const users  = latest?.user_count
  const scenarioLabel = users
    ? (SCENARIO_LABELS[users] || `${formatNumber(users)} users`)
    : null

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: '1rem', flexWrap: 'wrap' }}>
        <h1>Performance Benchmark Dashboard</h1>
        {lastRefresh && (
          <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
            Last refreshed {lastRefresh} · auto-refreshes every 30 s
          </span>
        )}
        <button
          className="ghost-btn"
          style={{ fontSize: '0.8rem', padding: '0.4rem 0.9rem', marginLeft: 'auto' }}
          onClick={load}
          disabled={loading}
        >
          {loading ? 'Refreshing…' : '⟳ Refresh'}
        </button>
      </div>

      <p style={{ color: 'var(--text-muted)', marginTop: '-0.25rem' }}>
        Results are stored by Locust's <code>on_test_stop</code> hook and rendered here automatically.
      </p>

      {error && <Card><p className="error-text">{error}</p></Card>}

      {/* ── No data state ──────────────────────────────────────────────── */}
      {!loading && data && !data.has_data && (
        <Card title="No Benchmark Runs Yet">
          <div className="notes">
            <p>Run Locust to generate benchmark data:</p>
            <pre className="bm-code">{`# Option 1 — Locust web UI (interactive)
docker compose up locust
# Open http://localhost:8089 and click Start

# Option 2 — Headless (100 users, smoke test)
docker compose run --rm locust locust \\
  --headless --users 100 --spawn-rate 10 \\
  --run-time 60s --host http://backend:8000

# Option 3 — Headless (1 000 users, load test)
docker compose run --rm locust locust \\
  --headless --users 1000 --spawn-rate 50 \\
  --run-time 120s --host http://backend:8000

# Option 4 — Headless (10 000 users, stress test)
docker compose run --rm locust locust \\
  --headless --users 10000 --spawn-rate 200 \\
  --run-time 300s --host http://backend:8000`}</pre>
            <p style={{ marginTop: '0.75rem', color: 'var(--text-muted)' }}>
              After the run completes, results are stored automatically
              and this page will update on the next 30-second refresh.
            </p>
          </div>
        </Card>
      )}

      {/* ── Results ─────────────────────────────────────────────────────── */}
      {latest && (
        <>
          {/* Scenario header */}
          {scenarioLabel && (
            <div className="bm-scenario-badge">
              <span className="bm-scenario-icon">⚡</span>
              <div>
                <div className="bm-scenario-label">Latest run scenario</div>
                <div className="bm-scenario-value">{scenarioLabel}</div>
                <div className="bm-scenario-sub">
                  {latest.timestamp
                    ? `Ran at ${new Date(latest.timestamp).toLocaleString()}`
                    : ''}
                  {latest.duration_seconds
                    ? ` · ${latest.duration_seconds}s duration`
                    : ''}
                  {data.history_count > 0
                    ? ` · ${data.history_count} total runs stored`
                    : ''}
                </div>
              </div>
            </div>
          )}

          <div className="export-row" style={{ display: 'flex', gap: '0.5rem', marginBottom: '1.5rem' }}>
            <button className="primary-btn" onClick={handleGenerateReport} disabled={reportLoading}>
              {reportLoading ? 'Generating PDF...' : '📄 Generate PDF Report'}
            </button>
          </div>

          {/* ── Primary KPIs ───────────────────────────────────────────── */}
          <div className="kpi-grid" style={{ marginBottom: '1.5rem' }}>
            <KpiCard
              label="Throughput"
              value={`${latest.requests_per_sec} req/s`}
              hint={<>Total: {formatNumber(latest.total_requests)} requests <Trend delta={trend.rps_delta_pct} /></>}
            />
            <KpiCard
              label="Avg Latency"
              value={<span style={{ color: latencyColor(latest.avg_latency_ms) }}>{latest.avg_latency_ms} ms</span>}
              hint="Mean response time"
            />
            <KpiCard
              label="P95 Latency"
              value={<span style={{ color: latencyColor(latest.p95_latency_ms) }}>{latest.p95_latency_ms} ms</span>}
              hint={<>Target ≤ 500 ms <LatencyTrend delta={trend.p95_delta_pct} /></>}
            />
            <KpiCard
              label="P99 Latency"
              value={<span style={{ color: latencyColor(latest.p99_latency_ms) }}>{latest.p99_latency_ms} ms</span>}
              hint={<>Tail latency <LatencyTrend delta={trend.p99_delta_pct} /></>}
            />
            <KpiCard
              label="Error Rate"
              value={<span style={{ color: errorColor(latest.error_rate_pct) }}>{latest.error_rate_pct}%</span>}
              hint={<>Target &lt; 1% <Trend delta={trend.error_delta_pct} /></>}
            />
            <KpiCard
              label="Throughput MB/s"
              value={latest.throughput_mb_s ?? '—'}
              hint="Data transferred per second"
            />
          </div>

          {/* ── Latency bar chart (visual) ─────────────────────────────── */}
          <Card title="Latency Distribution" subtitle="Visual comparison of avg / P95 / P99">
            {[
              { label: 'Avg latency',  ms: latest.avg_latency_ms },
              { label: 'P95 latency',  ms: latest.p95_latency_ms },
              { label: 'P99 latency',  ms: latest.p99_latency_ms },
            ].map(({ label, ms }) => (
              <div key={label} style={{ marginBottom: '0.85rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.82rem', color: 'var(--text-muted)', marginBottom: '0.3rem' }}>
                  <span>{label}</span>
                  <span style={{ color: latencyColor(ms), fontWeight: 600 }}>{ms} ms</span>
                </div>
                <div className="load-bar" style={{ height: '8px', borderRadius: '999px' }}>
                  <div
                    className="load-fill"
                    style={{
                      width: `${Math.min(ms / 20, 100)}%`,
                      background: latencyColor(ms),
                      borderRadius: '999px',
                      transition: 'width 0.5s ease',
                    }}
                  />
                </div>
              </div>
            ))}
            <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.5rem' }}>
              Bar width is proportional to latency (2000 ms = 100% width). Green ≤ 100 ms · Yellow ≤ 500 ms · Red &gt; 500 ms.
            </p>
          </Card>

          {/* ── Scaling recommendations ────────────────────────────────── */}
          {recs.length > 0 && (
            <Card title="Scaling Recommendations" subtitle="Auto-generated from benchmark results">
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                {recs.map((r, i) => (
                  <div key={i} className={`bm-rec bm-rec-${r.priority}`}>
                    <span className="bm-rec-icon">{priorityIcon(r.priority)}</span>
                    <div>
                      <div className="bm-rec-action">{r.action}</div>
                      <div className="bm-rec-reason">{r.reason}</div>
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {/* ── Per-endpoint breakdown ─────────────────────────────────── */}
          {perEp.length > 0 && (
            <Card title="Per-Endpoint Breakdown" subtitle="Sorted by P95 latency descending">
              <div className="bm-table-wrap">
                <table className="bm-table">
                  <thead>
                    <tr>
                      <th>Endpoint</th>
                      <th>Method</th>
                      <th>Requests</th>
                      <th>Failures</th>
                      <th>Avg ms</th>
                      <th>P95 ms</th>
                      <th>P99 ms</th>
                      <th>RPS</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[...perEp]
                      .sort((a, b) => (b.p95_ms || 0) - (a.p95_ms || 0))
                      .map((ep, i) => (
                        <tr key={i}>
                          <td className="bm-ep-name">{ep.name}</td>
                          <td><span className={`bm-method bm-method-${(ep.method || 'GET').toLowerCase()}`}>{ep.method || 'GET'}</span></td>
                          <td className="mono-text">{formatNumber(ep.requests)}</td>
                          <td className="mono-text" style={{ color: ep.failures > 0 ? 'var(--error)' : 'var(--text-muted)' }}>
                            {ep.failures}
                          </td>
                          <td className="mono-text" style={{ color: latencyColor(ep.avg_ms) }}>{ep.avg_ms}</td>
                          <td className="mono-text" style={{ color: latencyColor(ep.p95_ms), fontWeight: 600 }}>{ep.p95_ms}</td>
                          <td className="mono-text" style={{ color: latencyColor(ep.p99_ms) }}>{ep.p99_ms}</td>
                          <td className="mono-text">{ep.rps}</td>
                        </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}

          {/* ── History table ──────────────────────────────────────────── */}
          {history.length > 1 && (
            <Card title="Run History" subtitle="Last 10 benchmark runs — newest first">
              <div className="bm-table-wrap">
                <table className="bm-table">
                  <thead>
                    <tr>
                      <th>Timestamp</th>
                      <th>Users</th>
                      <th>RPS</th>
                      <th>Avg ms</th>
                      <th>P95 ms</th>
                      <th>Error %</th>
                      <th>Requests</th>
                    </tr>
                  </thead>
                  <tbody>
                    {history.map((run, i) => (
                      <tr key={run.run_id || i} style={{ opacity: i === 0 ? 1 : 0.75 }}>
                        <td style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                          {run.timestamp
                            ? new Date(run.timestamp).toLocaleString()
                            : run.stored_at
                              ? new Date(run.stored_at).toLocaleString()
                              : '—'}
                        </td>
                        <td className="mono-text">{formatNumber(run.user_count)}</td>
                        <td className="mono-text">{run.requests_per_sec}</td>
                        <td className="mono-text" style={{ color: latencyColor(run.avg_latency_ms) }}>{run.avg_latency_ms}</td>
                        <td className="mono-text" style={{ color: latencyColor(run.p95_latency_ms), fontWeight: 600 }}>{run.p95_latency_ms}</td>
                        <td className="mono-text" style={{ color: errorColor(run.error_rate_pct) }}>{run.error_rate_pct}%</td>
                        <td className="mono-text">{formatNumber(run.total_requests)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </>
      )}

      {/* ── How to run (always visible) ───────────────────────────────── */}
      <Card title="Load Test Scenarios" subtitle="Three user-count presets — copy and run in terminal.">
        <div className="notes">
          {[
            { users: '100',   spawn: '10',  time: '60s',  label: 'Smoke Test' },
            { users: '1000',  spawn: '50',  time: '120s', label: 'Load Test' },
            { users: '10000', spawn: '200', time: '300s', label: 'Stress Test' },
          ].map(({ users, spawn, time, label }) => (
            <div key={users} style={{ marginBottom: '1.25rem' }}>
              <strong>{users} users — {label}</strong>
              <pre className="bm-code">{`docker compose run --rm locust locust \\
  --headless \\
  --users ${users} --spawn-rate ${spawn} --run-time ${time} \\
  --host http://backend:8000 \\
  --csv /locust/reports/benchmark`}</pre>
            </div>
          ))}
          <p style={{ color: 'var(--text-muted)', fontSize: '0.83rem' }}>
            After each run completes, the benchmark is automatically stored in MongoDB
            and the dashboard updates within 30 s.
            Markdown + JSON reports are written to <code>./locust/reports/</code>.
          </p>
        </div>
      </Card>
    </div>
  )
}
