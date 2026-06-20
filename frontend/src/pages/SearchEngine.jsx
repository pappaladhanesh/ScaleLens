import { useState } from 'react'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Cell,
} from 'recharts'
import Card from '../components/Card.jsx'
import KpiCard from '../components/KpiCard.jsx'
import QueryPipeline from '../components/QueryPipeline.jsx'
import { api } from '../api/client.js'
import { parseCsvDocuments } from '../utils/searchCsv.js'
import { formatNumber } from '../utils/format.js'

// Search Engine module: build an inverted index, then compare indexed vs
// full-scan search with latency / scan / improvement visualizations.
export default function SearchEngine() {
  const [docCount, setDocCount] = useState(2000)
  const [csvDocs, setCsvDocs] = useState(null)
  const [csvName, setCsvName] = useState('')
  const [index, setIndex] = useState(null) // IndexBuildResponse
  const [query, setQuery] = useState('search latency scaling')
  const [comparison, setComparison] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [reportLoading, setReportLoading] = useState(false)

  const onCsv = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    const docs = parseCsvDocuments(await file.text())
    setCsvDocs(docs)
    setCsvName(`${file.name} (${docs.length} docs)`)
  }

  const clearCsv = () => {
    setCsvDocs(null)
    setCsvName('')
  }

  const build = async () => {
    setBusy(true)
    setError('')
    setComparison(null)
    try {
      const payload = csvDocs?.length
        ? { documents: csvDocs }
        : { doc_count: docCount }
      setIndex(await api.buildIndex(payload))
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const runSearch = async () => {
    if (!index) return
    setBusy(true)
    setError('')
    try {
      const res = await api.searchQuery({
        index_id: index.stats.index_id,
        query,
        top_k: 10,
      })
      setComparison(res)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const handleGenerateReport = async () => {
    setReportLoading(true)
    try {
      const payload = {
        total_documents: index.stats.document_count,
        unique_tokens: index.stats.unique_terms,
        build_time_ms: index.stats.build_time_ms,
        strategy: 'Indexed',
        count: comparison.indexed.hits.length,
        latency_ms: comparison.indexed.latency_ms,
        stats: {
          documents_scanned: comparison.indexed.documents_scanned,
          improvement_percentage: comparison.latency_improvement_pct
        }
      }
      const res = await api.generateReport('search', payload)
      if (res.success) {
        alert('Report generated successfully! Check the Reports Center to download it.')
      }
    } catch (err) {
      alert(`Failed to generate report: ${err.message}`)
    } finally {
      setReportLoading(false)
    }
  }

  const latencyData = comparison
    ? [
        { strategy: 'Full Scan', ms: comparison.full_scan.latency_ms },
        { strategy: 'Indexed', ms: comparison.indexed.latency_ms },
      ]
    : []
  const scanData = comparison
    ? [
        { strategy: 'Full Scan', docs: comparison.full_scan.documents_scanned },
        { strategy: 'Indexed', docs: comparison.indexed.documents_scanned },
      ]
    : []

  return (
    <div>
      <h1>Search Engine</h1>
      <p style={{ color: 'var(--text-muted)', marginTop: '-0.25rem' }}>
        Build an inverted index, then compare indexed search against a full scan.
      </p>

      <Card title="1. Build the Index" subtitle="Generate synthetic documents or upload a CSV (title,body).">
        <div className="form-grid">
          <label className="field">
            <span>Synthetic document count</span>
            <input
              type="number" min="1" max="50000" disabled={!!csvDocs}
              value={docCount}
              onChange={(e) => setDocCount(Number(e.target.value))}
            />
          </label>
          <label className="field">
            <span>Optional CSV upload</span>
            <input type="file" accept=".csv" onChange={onCsv} />
          </label>
        </div>
        {csvName && (
          <div className="csv-note">
            Using {csvName}{' '}
            <button className="link-btn" onClick={clearCsv}>clear</button>
          </div>
        )}
        <div className="actions">
          <button className="primary-btn" onClick={build} disabled={busy}>
            {busy ? 'Working\u2026' : 'Build Index'}
          </button>
        </div>
        {error && <p className="error-text">{error}</p>}
      </Card>

      {index && (
        <>
          <div className="kpi-grid">
            <KpiCard label="Documents" value={formatNumber(index.stats.document_count)} />
            <KpiCard label="Unique terms" value={formatNumber(index.stats.unique_terms)} />
            <KpiCard label="Index size (postings)"
                     value={formatNumber(index.stats.total_postings)}
                     hint="term to doc entries" />
            <KpiCard label="Build time"
                     value={`${(index.stats.build_time_ms || 0).toFixed(2)} ms`} />
          </div>

          <Card title="2. Search" subtitle="Runs indexed and full-scan search for direct comparison.">
            <div className="search-row">
              <input
                className="search-input"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Enter a query..."
                onKeyDown={(e) => e.key === 'Enter' && runSearch()}
              />
              <button className="primary-btn" onClick={runSearch} disabled={busy}>
                Search
              </button>
            </div>
          </Card>
        </>
      )}

      {comparison && (
        <>
          <div className="kpi-grid">
            <KpiCard label="Latency improvement"
                     value={`${comparison.latency_improvement_pct}%`}
                     hint="Indexed vs full scan" />
            <KpiCard label="Scan reduction"
                     value={`${comparison.scan_reduction_pct}%`}
                     hint="Fewer docs inspected" />
            <KpiCard label="Indexed scanned"
                     value={formatNumber(comparison.indexed.documents_scanned)} />
            <KpiCard label="Full scan scanned"
                     value={formatNumber(comparison.full_scan.documents_scanned)} />
          </div>

          <div className="export-row" style={{ display: 'flex', gap: '0.5rem', marginBottom: '1.5rem' }}>
            <button className="primary-btn" onClick={handleGenerateReport} disabled={reportLoading}>
              {reportLoading ? 'Generating PDF...' : '📄 Generate PDF Report'}
            </button>
          </div>

          <Card title="Query Execution Pipeline" subtitle="Lifecycle of the search request.">
            <QueryPipeline comparison={comparison} />
          </Card>

          <div className="chart-2col">
            <Card title="Query Latency (ms)">
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={latencyData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="strategy" stroke="var(--text-muted)" />
                  <YAxis stroke="var(--text-muted)" />
                  <Tooltip contentStyle={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)' }} />
                  <Bar dataKey="ms" radius={[6, 6, 0, 0]}>
                    <Cell fill="#f59e0b" />
                    <Cell fill="var(--accent)" />
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </Card>

            <Card title="Documents Scanned">
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={scanData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="strategy" stroke="var(--text-muted)" />
                  <YAxis stroke="var(--text-muted)" />
                  <Tooltip contentStyle={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)' }} />
                  <Bar dataKey="docs" radius={[6, 6, 0, 0]}>
                    <Cell fill="#f59e0b" />
                    <Cell fill="var(--accent)" />
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </Card>
          </div>

          <Card title={`Results (${comparison.indexed.hits.length})`}
                subtitle="Ranked by relevance score (term frequency).">
            <table className="data-table">
              <thead>
                <tr><th>Doc ID</th><th>Title</th><th>Score</th></tr>
              </thead>
              <tbody>
                {comparison.indexed.hits.map((h) => (
                  <tr key={h.id}>
                    <td>{h.id}</td><td>{h.title}</td><td>{h.score}</td>
                  </tr>
                ))}
                {comparison.indexed.hits.length === 0 && (
                  <tr><td colSpan="3">No matching documents.</td></tr>
                )}
              </tbody>
            </table>
          </Card>
        </>
      )}

      {index && (
        <>
          <Card title="How the Inverted Index Works"
                subtitle="Term to document mappings (top terms by document frequency).">
            <div className="term-map">
              {index.term_mappings.map((m) => (
                <div className="term-row" key={m.term}>
                  <span className="term-key">{m.term}</span>
                  <span className="term-arrow">&rarr;</span>
                  <span className="term-docs">
                    {m.document_ids.slice(0, 12).map((id) => (
                      <span className="doc-chip" key={id}>doc {id}</span>
                    ))}
                    {m.document_ids.length > 12 && (
                      <span className="doc-more">+{m.document_ids.length - 12} more</span>
                    )}
                  </span>
                </div>
              ))}
            </div>
          </Card>

          <Card title="Architecture Notes" subtitle="Why indexing improves search complexity.">
            <div className="notes">
              <p>
                A <strong>full scan</strong> inspects every document for every
                query: with <code>N</code> documents of average length
                <code> L</code>, each query costs <code>O(N &times; L)</code>.
                As the corpus grows, latency grows linearly with it.
              </p>
              <p>
                An <strong>inverted index</strong> precomputes a mapping from
                each term to the documents containing it. A query then only
                touches the postings lists of its query terms, so cost is
                roughly <code>O(T + R)</code> &mdash; the number of query terms
                <code> T</code> plus the number of matching documents
                <code> R</code> &mdash; independent of total corpus size.
              </p>
              <p>
                The trade-off is a one-time build cost of
                <code> O(N &times; L)</code> and extra storage for the postings
                lists. This is the same principle behind Lucene and
                Elasticsearch, and it is why search systems index ahead of time
                rather than scanning on demand.
              </p>
            </div>
          </Card>
        </>
      )}
    </div>
  )
}
