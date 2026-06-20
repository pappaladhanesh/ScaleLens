import { useState } from 'react'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Cell,
} from 'recharts'
import Card from '../components/Card.jsx'
import KpiCard from '../components/KpiCard.jsx'
import { api } from '../api/client.js'
import { parseCsvKeys } from '../utils/csv.js'
import { formatBytes, formatNumber } from '../utils/format.js'

const DEFAULTS = {
  node_count: 5,
  replication_factor: 2,
  record_count: 5000,
  avg_record_bytes: 1024,
  vnodes: 150,
}

export default function DataDistribution() {
  const [form, setForm] = useState(DEFAULTS)
  const [csvKeys, setCsvKeys] = useState(null)
  const [csvName, setCsvName] = useState('')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const update = (field) => (e) =>
    setForm((f) => ({ ...f, [field]: Number(e.target.value) }))

  const onCsv = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    const text = await file.text()
    const keys = parseCsvKeys(text)
    setCsvKeys(keys)
    setCsvName(`${file.name} (${keys.length} records)`)
  }

  const clearCsv = () => {
    setCsvKeys(null)
    setCsvName('')
  }

  const run = async () => {
    setLoading(true)
    setError('')
    try {
      const payload = { ...form }
      // When a CSV is loaded, its keys drive distribution instead of synthetic data.
      if (csvKeys && csvKeys.length) {
        payload.record_keys = csvKeys
        payload.record_count = csvKeys.length
      }
      const data = await api.simulateDistribution(payload)
      setResult(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const chartData =
    result?.nodes.map((n) => ({
      node: n.node,
      records: n.total_records,
      storageMB: +(n.storage_bytes / (1024 * 1024)).toFixed(2),
      load: n.load_percentage,
    })) ?? []

  return (
    <div>
      <h1>Data Distribution</h1>
      <p style={{ color: 'var(--text-muted)', marginTop: '-0.25rem' }}>
        Consistent hashing spreads records (and their replicas) across nodes.
      </p>

      <Card title="Simulation Inputs">
        <div className="form-grid">
          <Field label="Number of nodes">
            <input type="number" min="1" max="100"
                   value={form.node_count} onChange={update('node_count')} />
          </Field>
          <Field label="Replication factor">
            <input type="number" min="1" max="10"
                   value={form.replication_factor} onChange={update('replication_factor')} />
          </Field>
          <Field label="Dataset size (records)">
            <input type="number" min="1" disabled={!!csvKeys}
                   value={form.record_count} onChange={update('record_count')} />
          </Field>
          <Field label="Avg record size (bytes)">
            <input type="number" min="1"
                   value={form.avg_record_bytes} onChange={update('avg_record_bytes')} />
          </Field>
          <Field label="Virtual nodes per node">
            <input type="number" min="1" max="1000"
                   value={form.vnodes} onChange={update('vnodes')} />
          </Field>
          <Field label="Optional CSV upload">
            <input type="file" accept=".csv" onChange={onCsv} />
          </Field>
        </div>
        {csvName && (
          <div className="csv-note">
            Using {csvName}{' '}
            <button className="link-btn" onClick={clearCsv}>clear</button>
          </div>
        )}
        <div className="actions">
          <button className="primary-btn" onClick={run} disabled={loading}>
            {loading ? 'Simulating\u2026' : 'Run Simulation'}
          </button>
        </div>
        {error && <p className="error-text">{error}</p>}
      </Card>

      {result && (
        <>
          <div className="kpi-grid">
            <KpiCard label="Records" value={formatNumber(result.record_count)} />
            <KpiCard label="Total data" value={formatBytes(result.total_data_bytes)} />
            <KpiCard label="Storage / node"
                     value={formatBytes(result.storage_per_node_bytes)}
                     hint="TotalData / Nodes" />
            <KpiCard label="Replication storage"
                     value={formatBytes(result.replication_storage_bytes)}
                     hint={`\u00d7${result.replication_factor} factor`} />
          </div>

          <Card title="Records per Node" subtitle="Primaries + replicas held by each node.">
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                <XAxis dataKey="node" stroke="var(--text-muted)" />
                <YAxis stroke="var(--text-muted)" />
                <Tooltip contentStyle={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)' }} />
                <Bar dataKey="records" radius={[6, 6, 0, 0]} fill="var(--accent)" />
              </BarChart>
            </ResponsiveContainer>
          </Card>

          <Card title="Storage Distribution (MB)" subtitle="Storage footprint per node.">
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                <XAxis dataKey="node" stroke="var(--text-muted)" />
                <YAxis stroke="var(--text-muted)" />
                <Tooltip contentStyle={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)' }} />
                <Bar dataKey="storageMB" radius={[6, 6, 0, 0]}>
                  {chartData.map((_, i) => (
                    <Cell key={i} fill={i % 2 ? 'var(--accent-soft)' : 'var(--accent)'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </Card>

          <Card title="Node Utilization">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Node</th><th>Primary</th><th>Total</th>
                  <th>Storage</th><th>Load %</th>
                </tr>
              </thead>
              <tbody>
                {result.nodes.map((n) => (
                  <tr key={n.node}>
                    <td>{n.node}</td>
                    <td>{formatNumber(n.primary_records)}</td>
                    <td>{formatNumber(n.total_records)}</td>
                    <td>{formatBytes(n.storage_bytes)}</td>
                    <td>
                      <div className="load-bar">
                        <div className="load-fill" style={{ width: `${n.load_percentage}%` }} />
                        <span>{n.load_percentage}%</span>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>

          <Card title="Shard Map (sample)" subtitle="Primary and replica placement for the first records.">
            <table className="data-table">
              <thead>
                <tr><th>Key</th><th>Primary</th><th>Replicas</th></tr>
              </thead>
              <tbody>
                {result.shard_map_sample.map((s) => (
                  <tr key={s.key}>
                    <td>{s.key}</td>
                    <td>{s.primary}</td>
                    <td>{s.replicas.join(', ') || '\u2014'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </>
      )}
    </div>
  )
}

function Field({ label, children }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
    </label>
  )
}
