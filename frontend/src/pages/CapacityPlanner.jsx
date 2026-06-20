import { useState } from 'react'
import {
  AreaChart, Area, LineChart, Line, BarChart, Bar,
  XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Legend,
} from 'recharts'
import Card from '../components/Card.jsx'
import KpiCard from '../components/KpiCard.jsx'
import ProjectionTimeline from '../components/ProjectionTimeline.jsx'
import { api } from '../api/client.js'
import { WORKLOAD_PRESETS } from '../utils/presets.js'
import { exportJson, exportCsv } from '../utils/export.js'
import { formatNumber } from '../utils/format.js'

const DEFAULT = WORKLOAD_PRESETS['SaaS Application']
const usd = (n) => `$${formatNumber(Math.round(n))}`

export default function CapacityPlanner() {
  const [wl, setWl] = useState(DEFAULT)
  const [forecast, setForecast] = useState(null)
  const [recs, setRecs] = useState([])
  const [compare, setCompare] = useState(null) // second forecast for comparison
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [reportLoading, setReportLoading] = useState(false)

  const upd = (f) => (e) =>
    setWl((w) => ({ ...w, [f]: Number(e.target.value) }))

  const applyPreset = (name) => setWl(WORKLOAD_PRESETS[name])

  const run = async () => {
    setBusy(true); setError('')
    try {
      const [fc, rc] = await Promise.all([
        api.capacityForecast(wl),
        api.capacityRecommend(wl),
      ])
      setForecast(fc)
      setRecs(rc.recommendations)
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  // Run a second forecast with replication factor +1 for side-by-side compare.
  const runComparison = async () => {
    setBusy(true); setError('')
    try {
      const variant = { ...wl, replication_factor: wl.replication_factor + 1 }
      setCompare(await api.capacityForecast(variant))
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  const handleGenerateReport = async () => {
    setReportLoading(true)
    try {
      const payload = { ...wl, projections: forecast.projections, recommendations: recs }
      const res = await api.generateReport('capacity', payload)
      if (res.success) {
        alert('Report generated successfully! Check the Reports Center to download it.')
      }
    } catch (err) {
      alert(`Failed to generate report: ${err.message}`)
    } finally {
      setReportLoading(false)
    }
  }

  // Series across [current, 3m, 6m, 12m] for the growth charts.
  const series = forecast
    ? [forecast.current, ...forecast.projections].map((s) => ({
        label: s.month === 0 ? 'Now' : `${s.month}m`,
        storage: s.stored_gb,
        requests: s.monthly_requests,
        nodes: s.required_nodes,
        cost: s.total_monthly_cost,
      }))
    : []

  const c = forecast?.current

  return (
    <div>
      <h1>Capacity Planner</h1>
      <p style={{ color: 'var(--text-muted)', marginTop: '-0.25rem' }}>
        Estimate infrastructure, storage, throughput and cost as you scale.
      </p>

      <Card title="Workload Assumptions" subtitle="Pick a preset or edit the inputs.">
        <div className="preset-row">
          {Object.keys(WORKLOAD_PRESETS).map((name) => (
            <button key={name} className="chip-btn" onClick={() => applyPreset(name)}>
              {name}
            </button>
          ))}
        </div>
        <div className="form-grid">
          <label className="field"><span>Daily active users</span>
            <input type="number" min="1" value={wl.dau} onChange={upd('dau')} /></label>
          <label className="field"><span>Requests / user / day</span>
            <input type="number" min="1" value={wl.requests_per_user}
                   onChange={upd('requests_per_user')} /></label>
          <label className="field"><span>Avg payload (KB)</span>
            <input type="number" min="0.1" step="0.1" value={wl.avg_payload_kb}
                   onChange={upd('avg_payload_kb')} /></label>
          <label className="field"><span>Monthly growth (%)</span>
            <input type="number" min="0" max="100" value={wl.monthly_growth_pct}
                   onChange={upd('monthly_growth_pct')} /></label>
          <label className="field"><span>Replication factor</span>
            <input type="number" min="1" max="10" value={wl.replication_factor}
                   onChange={upd('replication_factor')} /></label>
          <label className="field"><span>Retention (days)</span>
            <input type="number" min="1" value={wl.retention_days}
                   onChange={upd('retention_days')} /></label>
        </div>
        <div className="actions">
          <button className="primary-btn" onClick={run} disabled={busy}>
            {busy ? 'Computing...' : 'Generate Forecast'}
          </button>
          {forecast && (
            <button className="ghost-btn" onClick={runComparison} disabled={busy}>
              Compare RF {wl.replication_factor} vs {wl.replication_factor + 1}
            </button>
          )}
        </div>
        {error && <p className="error-text">{error}</p>}
      </Card>

      {forecast && (
        <>
          <div className="kpi-grid">
            <KpiCard label="Monthly cost" value={usd(c.total_monthly_cost)} />
            <KpiCard label="Peak RPS" value={formatNumber(Math.round(c.peak_rps))} />
            <KpiCard label="Storage required" value={`${formatNumber(Math.round(c.stored_gb))} GB`} />
            <KpiCard label="Nodes required" value={c.required_nodes}
                     hint={`${c.required_shards} shards`} />
            <KpiCard label="Cluster utilization" value={`${c.cluster_utilization_pct}%`} />
          </div>

          <div className="export-row" style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '1.5rem' }}>
            <button className="ghost-btn" onClick={() => exportJson(forecast)}>Export JSON</button>
            <button className="ghost-btn" onClick={() => exportCsv(forecast)}>Export CSV</button>
            <button className="primary-btn" onClick={handleGenerateReport} disabled={reportLoading}>
              {reportLoading ? 'Generating PDF...' : '📄 Generate PDF Report'}
            </button>
          </div>

          <Card title="Executive Projection Timeline" subtitle="Forecasted metrics at key milestones.">
            <ProjectionTimeline series={series} />
          </Card>

          <div className="chart-2col">
            <Card title="Storage Growth (GB)">
              <ResponsiveContainer width="100%" height={240}>
                <AreaChart data={series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="label" stroke="var(--text-muted)" />
                  <YAxis stroke="var(--text-muted)" />
                  <Tooltip contentStyle={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)' }} />
                  <Area type="monotone" dataKey="storage" stroke="var(--accent)"
                        fill="var(--accent-muted)" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            </Card>

            <Card title="Request Growth (monthly)">
              <ResponsiveContainer width="100%" height={240}>
                <LineChart data={series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="label" stroke="var(--text-muted)" />
                  <YAxis stroke="var(--text-muted)" />
                  <Tooltip contentStyle={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)' }} />
                  <Line type="monotone" dataKey="requests" stroke="#22c55e" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </Card>

            <Card title="Infrastructure Growth (nodes)">
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="label" stroke="var(--text-muted)" />
                  <YAxis stroke="var(--text-muted)" />
                  <Tooltip contentStyle={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)' }} />
                  <Bar dataKey="nodes" fill="var(--accent)" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </Card>

            <Card title="Cost Growth (USD / month)">
              <ResponsiveContainer width="100%" height={240}>
                <AreaChart data={series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="label" stroke="var(--text-muted)" />
                  <YAxis stroke="var(--text-muted)" />
                  <Tooltip contentStyle={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)' }} />
                  <Area type="monotone" dataKey="cost" stroke="#f59e0b"
                        fill="rgba(245,158,11,0.15)" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            </Card>
          </div>

          {compare && (
            <Card title="Comparison"
                  subtitle={`RF ${forecast.workload.replication_factor} vs RF ${compare.workload.replication_factor} (12-month projection).`}>
              <ResponsiveContainer width="100%" height={260}>
                <BarChart data={[
                  {
                    metric: 'Storage (GB)',
                    a: forecast.projections.at(-1).stored_gb,
                    b: compare.projections.at(-1).stored_gb,
                  },
                  {
                    metric: 'Nodes',
                    a: forecast.projections.at(-1).required_nodes,
                    b: compare.projections.at(-1).required_nodes,
                  },
                  {
                    metric: 'Monthly cost',
                    a: forecast.projections.at(-1).total_monthly_cost,
                    b: compare.projections.at(-1).total_monthly_cost,
                  },
                ]}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="metric" stroke="var(--text-muted)" />
                  <YAxis stroke="var(--text-muted)" />
                  <Tooltip contentStyle={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)' }} />
                  <Legend />
                  <Bar name={`RF ${forecast.workload.replication_factor}`} dataKey="a" fill="var(--accent)" radius={[6, 6, 0, 0]} />
                  <Bar name={`RF ${compare.workload.replication_factor}`} dataKey="b" fill="#f59e0b" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </Card>
          )}

          {recs.length > 0 && (
            <Card title="Scaling Recommendations" subtitle="Generated from the 12-month projection.">
              <div className="rec-list">
                {recs.map((r, i) => (
                  <div className="rec-item" key={i}>
                    <span className={`rec-priority ${r.priority}`}>{r.priority}</span>
                    <div>
                      <strong>{r.action}</strong>
                      <p>{r.reason}</p>
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          )}

          <Card title="Capacity Planning Notes" subtitle="Assumptions, bottlenecks and trade-offs.">
            <div className="notes">
              <p>
                <strong>Why systems shard as they grow.</strong> A single node
                has finite CPU, memory and disk. Sharding partitions data across
                many nodes so storage and throughput scale
                <em> horizontally</em> rather than hitting a single-machine
                ceiling.
              </p>
              <p>
                <strong>Why replication increases reliability.</strong> Keeping
                <code> {forecast.workload.replication_factor}</code> copies of
                each shard means a node failure does not cause data loss or an
                outage &mdash; traffic fails over to a replica.
              </p>
              <p>
                <strong>Why caching reduces infrastructure cost.</strong> Cache
                hits never reach the backend, so a cache layer cuts required
                nodes and egress, directly lowering monthly cost for
                read-heavy workloads.
              </p>
              <p>
                <strong>Why forecasting matters.</strong> Capacity changes lag
                demand. Projecting storage, RPS, nodes and cost over 3/6/12
                months lets you provision <em>ahead</em> of bottlenecks instead
                of reacting to outages. Assumptions here: peak = 10x average,
                {' '}5k RPS/node, 2 TB/node, 70% target utilisation.
              </p>
            </div>
          </Card>
        </>
      )}
    </div>
  )
}
