import { useState } from 'react'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
  Cell, LineChart, Line, Legend,
} from 'recharts'
import Card from '../components/Card.jsx'
import KpiCard from '../components/KpiCard.jsx'
import NodeTopology from '../components/NodeTopology.jsx'
import { api } from '../api/client.js'

const DEFAULTS = { node_count: 6, shard_count: 60, replication_factor: 3 }

export default function FailureSimulator() {
  const [config, setConfig] = useState(DEFAULTS)
  const [state, setState] = useState(null) // current ClusterState
  const [report, setReport] = useState(null) // latest RecoveryReport
  const [before, setBefore] = useState(null) // metrics snapshot before action
  const [selected, setSelected] = useState(null)
  const [trend, setTrend] = useState([]) // availability over actions
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [reportLoading, setReportLoading] = useState(false)

  const upd = (f) => (e) => setConfig((c) => ({ ...c, [f]: Number(e.target.value) }))

  const pushTrend = (label, metrics) =>
    setTrend((t) => [
      ...t,
      {
        step: label,
        availability: metrics.availability_pct,
        coverage: metrics.replication_coverage_pct,
      },
    ])

  const create = async () => {
    setBusy(true); setError(''); setReport(null); setBefore(null)
    try {
      const s = await api.createCluster(config)
      setState(s)
      setSelected(s.nodes[0]?.name ?? null)
      setTrend([])
      pushTrend('start', s.metrics)
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  // Apply a SimulationResponse (before/after/report) to local state.
  const applyResult = (res) => {
    setBefore(res.before)
    setState(res.after)
    setReport(res.report)
    pushTrend('action', res.after.metrics)
  }

  const failSelected = async () => {
    if (!state || !selected) return
    setBusy(true); setError('')
    try {
      applyResult(await api.simulateFailure({
        cluster_id: state.cluster_id, node_names: [selected], degraded: false,
      }))
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  const degradeSelected = async () => {
    if (!state || !selected) return
    setBusy(true); setError('')
    try {
      applyResult(await api.simulateFailure({
        cluster_id: state.cluster_id, node_names: [selected], degraded: true,
      }))
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  const recoverSelected = async () => {
    if (!state || !selected) return
    setBusy(true); setError('')
    try {
      applyResult(await api.recoverNode({
        cluster_id: state.cluster_id, node_names: [selected],
      }))
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  const randomFail = async () => {
    if (!state) return
    setBusy(true); setError('')
    try {
      applyResult(await api.simulateRandomFailure({
        cluster_id: state.cluster_id, count: 1,
      }))
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  const multiFail = async () => {
    if (!state) return
    setBusy(true); setError('')
    try {
      applyResult(await api.simulateRandomFailure({
        cluster_id: state.cluster_id, count: 2,
      }))
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  const handleGenerateReport = async () => {
    if (!state) return
    setReportLoading(true)
    try {
      const m = state.metrics
      const payload = {
        total_nodes: config.node_count,
        failed_nodes_count: m.failed_nodes,
        replication_factor: config.replication_factor,
        data_loss_risk: m.data_loss_risk_pct > 0,
        recovery_time_ms: report ? report.recovery_time_ms : 0,
      }
      const res = await api.generateReport('failure', payload)
      if (res.success) {
        alert('Report generated successfully! Check the Reports Center to download it.')
      }
    } catch (err) {
      alert(`Failed to generate report: ${err.message}`)
    } finally {
      setReportLoading(false)
    }
  }

  const m = state?.metrics
  const coverageData = m
    ? [
        { name: 'Covered', value: m.replication_coverage_pct },
        { name: 'At risk', value: m.data_loss_risk_pct },
      ]
    : []

  return (
    <div>
      <h1>Failure Simulator</h1>
      <p style={{ color: 'var(--text-muted)', marginTop: '-0.25rem' }}>
        Fail nodes and watch shards fail over to surviving replicas.
      </p>

      <Card title="Provision Cluster">
        <div className="form-grid">
          <label className="field"><span>Nodes</span>
            <input type="number" min="1" max="100"
                   value={config.node_count} onChange={upd('node_count')} /></label>
          <label className="field"><span>Shards</span>
            <input type="number" min="1"
                   value={config.shard_count} onChange={upd('shard_count')} /></label>
          <label className="field"><span>Replication factor</span>
            <input type="number" min="1" max="10"
                   value={config.replication_factor}
                   onChange={upd('replication_factor')} /></label>
        </div>
        <div className="actions">
          <button className="primary-btn" onClick={create} disabled={busy}>
            {busy ? 'Working...' : 'Create Cluster'}
          </button>
        </div>
        {error && <p className="error-text">{error}</p>}
      </Card>

      {state && (
        <>
          <div className="kpi-grid">
            <KpiCard label="Availability" value={`${m.availability_pct}%`} />
            <KpiCard label="Active / Failed"
                     value={`${m.active_nodes} / ${m.failed_nodes}`} />
            <KpiCard label="Replication coverage"
                     value={`${m.replication_coverage_pct}%`}
                     hint="Shards with >= 2 copies" />
            <KpiCard label="Data loss risk" value={`${m.data_loss_risk_pct}%`} />
            <KpiCard label="Throughput impact" value={`${m.throughput_impact_pct}%`} />
          </div>

          <div className="export-row" style={{ display: 'flex', gap: '0.5rem', marginBottom: '1.5rem' }}>
            <button className="primary-btn" onClick={handleGenerateReport} disabled={reportLoading}>
              {reportLoading ? 'Generating PDF...' : '📄 Generate PDF Report'}
            </button>
          </div>

          <div className="sim-grid">
            <Card title="Cluster Topology" subtitle="Click a node to select it.">
              <NodeTopology nodes={state.nodes} selected={selected}
                            onSelect={setSelected} />
              <div className="legend">
                <span><i className="dot" style={{ background: 'var(--success)' }} /> Healthy</span>
                <span><i className="dot" style={{ background: 'var(--warning)' }} /> Degraded</span>
                <span><i className="dot" style={{ background: 'var(--error)' }} /> Offline</span>
              </div>
            </Card>

            <Card title="Controls" subtitle={selected ? `Selected: ${selected}` : 'No node selected'}>
              <div className="control-stack">
                <button className="primary-btn" onClick={failSelected} disabled={busy || !selected}>
                  Fail selected node
                </button>
                <button className="ghost-btn" onClick={degradeSelected} disabled={busy || !selected}>
                  Degrade selected node
                </button>
                <button className="ghost-btn" onClick={recoverSelected} disabled={busy || !selected}>
                  Recover selected node
                </button>
                <hr className="divider" />
                <button className="ghost-btn" onClick={randomFail} disabled={busy}>
                  Random failure
                </button>
                <button className="ghost-btn" onClick={multiFail} disabled={busy}>
                  Multi-node failure (x2)
                </button>
              </div>
            </Card>
          </div>

          {report && (
            <Card title="Recovery Report" subtitle="Result of the most recent action.">
              <div className="kpi-grid">
                <KpiCard label="Shards moved" value={report.shards_moved} />
                <KpiCard label="Replica promotions" value={report.promotions} />
                <KpiCard label="Shards at risk" value={report.shards_at_risk} />
                <KpiCard label="Shards lost" value={report.shards_lost} />
                <KpiCard label="Recovery time"
                         value={`${(report.recovery_time_ms || 0).toFixed(2)} ms`} />
              </div>
            </Card>
          )}

          {before && (
            <Card title="Before vs After" subtitle="Cluster metrics around the last action.">
              <ResponsiveContainer width="100%" height={260}>
                <BarChart data={[
                  { metric: 'Availability', before: before.metrics.availability_pct, after: m.availability_pct },
                  { metric: 'Coverage', before: before.metrics.replication_coverage_pct, after: m.replication_coverage_pct },
                  { metric: 'Throughput impact', before: before.metrics.throughput_impact_pct, after: m.throughput_impact_pct },
                ]}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="metric" stroke="var(--text-muted)" />
                  <YAxis stroke="var(--text-muted)" />
                  <Tooltip contentStyle={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)' }} />
                  <Legend />
                  <Bar dataKey="before" fill="#94a3b8" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="after" fill="var(--accent)" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </Card>
          )}

          <div className="chart-2col">
            <Card title="Replication Coverage">
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={coverageData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="name" stroke="var(--text-muted)" />
                  <YAxis stroke="var(--text-muted)" />
                  <Tooltip contentStyle={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)' }} />
                  <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                    <Cell fill="var(--success)" />
                    <Cell fill="var(--error)" />
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </Card>

            <Card title="Availability Trend" subtitle="Across simulated actions.">
              <ResponsiveContainer width="100%" height={240}>
                <LineChart data={trend}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="step" stroke="var(--text-muted)" />
                  <YAxis stroke="var(--text-muted)" domain={[0, 100]} />
                  <Tooltip contentStyle={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)' }} />
                  <Legend />
                  <Line type="monotone" dataKey="availability" stroke="var(--accent)" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="coverage" stroke="var(--success)" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </Card>
          </div>

          <Card title="Fault Tolerance Notes" subtitle="How this cluster survives failures.">
            <div className="notes">
              <p>
                <strong>Why replication prevents data loss.</strong> Each shard
                is stored on <code>{state.replication_factor}</code> distinct
                nodes. Losing one node only removes one copy, so a surviving
                replica can be <em>promoted</em> to primary. Data is lost only
                if <em>all</em> copies of a shard go offline simultaneously,
                which is why coverage and data-loss-risk are tracked above.
              </p>
              <p>
                <strong>Why consistent hashing reduces reshuffling.</strong>
                When a node fails, only the shards it owned move, and they move
                to their next node on the ring. A naive <code>hash % N</code>
                scheme would remap nearly every shard, saturating the network
                during recovery. The &quot;shards moved&quot; figure in the
                report stays proportional to the failed node&apos;s share.
              </p>
              <p>
                <strong>Failover process.</strong> Detect unavailable node &rarr;
                drop its copies &rarr; promote a surviving replica to primary
                &rarr; re-replicate to restore the replication factor &rarr;
                recompute availability and coverage.
              </p>
              <p>
                <strong>Trade-off.</strong> A higher replication factor improves
                availability and lowers data-loss risk, but multiplies storage
                and write cost. Real systems pick a factor (commonly 3) that
                balances durability against capacity spend.
              </p>
            </div>
          </Card>
        </>
      )}
    </div>
  )
}
