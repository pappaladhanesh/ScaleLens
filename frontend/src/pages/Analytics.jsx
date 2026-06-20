import { useEffect, useState, useCallback } from 'react'
import Card from '../components/Card.jsx'
import KpiCard from '../components/KpiCard.jsx'
import { api } from '../api/client.js'
import { formatNumber } from '../utils/format.js'

// Analytics overview + live Redis cache metrics + System Observability dashboard.
export default function Analytics() {
  const [data,         setData]         = useState(null)
  const [cache,        setCache]        = useState(null)
  const [health,       setHealth]       = useState(null)
  const [error,        setError]        = useState('')
  const [cacheError,   setCacheError]   = useState('')
  const [invalidating, setInvalidating] = useState(false)
  const [resetMsg,     setResetMsg]     = useState('')

  // Fetch analytics overview, cache stats, and health in parallel.
  const loadData = useCallback(() => {
    api.getAnalyticsOverview()
      .then(setData)
      .catch((err) => setError(err.message))

    api.getCacheStats()
      .then(setCache)
      .catch((err) => setCacheError(err.message))

    api.getHealth()
      .then(setHealth)
      .catch(() => {})
  }, [])

  useEffect(() => {
    loadData()
    // Auto-refresh cache stats + health every 15 s (same cadence as Prometheus).
    const id = setInterval(() => {
      api.getCacheStats().then(setCache).catch(() => {})
      api.getHealth().then(setHealth).catch(() => {})
    }, 15000)
    return () => clearInterval(id)
  }, [loadData])

  const handleInvalidate = async (module) => {
    setInvalidating(true)
    try {
      await api.invalidateCache(module)
      setResetMsg(`✓ ${module} cache invalidated`)
      setTimeout(() => setResetMsg(''), 3000)
      loadData()
    } catch (err) {
      setCacheError(err.message)
    } finally {
      setInvalidating(false)
    }
  }

  const handleResetMetrics = async () => {
    await api.resetCacheMetrics()
    setCache(null)
    setTimeout(() => api.getCacheStats().then(setCache).catch(() => {}), 200)
  }

  const redisUp  = cache?.redis_connected === true
  const mongoUp  = health?.mongo === 'connected'

  // Derived cache effectiveness label
  const hitRatio   = cache?.hit_ratio ?? 0
  const effectiveness =
    hitRatio >= 80 ? 'Excellent' :
    hitRatio >= 60 ? 'Good'      :
    hitRatio >= 30 ? 'Fair'      : 'Warming up'

  return (
    <div>
      <h1>Analytics Overview</h1>
      <p style={{ color: 'var(--text-muted)', marginTop: '-0.25rem' }}>
        Aggregated across every distribution simulation you have run.
      </p>

      {/* ── Distribution metrics ─────────────────────────────────────────── */}
      {error && <Card><p className="error-text">{error}</p></Card>}

      {data && (
        <div className="kpi-grid">
          <KpiCard label="Total simulations"       value={formatNumber(data.total_simulations)} />
          <KpiCard label="Total nodes"             value={formatNumber(data.total_nodes)} />
          <KpiCard label="Total records"           value={formatNumber(data.total_records)} />
          <KpiCard label="Avg storage utilization" value={`${data.average_storage_utilization}%`}
                   hint="Mean per-node load" />
          <KpiCard label="Replication overhead"    value={`${data.replication_overhead_percentage}%`}
                   hint="Extra storage vs single copy" />
        </div>
      )}

      {data && data.total_simulations === 0 && (
        <Card>
          <p style={{ color: 'var(--text-muted)' }}>
            No simulations yet. Run one in the Data Distribution module to populate these metrics.
          </p>
        </Card>
      )}

      {/* ── System Observability ─────────────────────────────────────────── */}
      <Card title="🔭 System Observability" subtitle="Live infrastructure health — auto-refreshes every 15 s.">

        {/* Service status row */}
        <div className="obs-status-row">
          <div className={`obs-status-badge ${mongoUp ? 'obs-up' : 'obs-down'}`}>
            <span className="dot" style={{ background: mongoUp ? 'var(--success)' : 'var(--error)', boxShadow: `0 0 8px ${mongoUp ? 'var(--success)' : 'var(--error)'}` }} />
            <div>
              <div className="obs-badge-label">MongoDB</div>
              <div className="obs-badge-value mono-text">{mongoUp ? 'Connected' : 'Unreachable'}</div>
            </div>
          </div>
          <div className={`obs-status-badge ${redisUp ? 'obs-up' : 'obs-down'}`}>
            <span className="dot" style={{ background: redisUp ? 'var(--success)' : 'var(--error)', boxShadow: `0 0 8px ${redisUp ? 'var(--success)' : 'var(--error)'}` }} />
            <div>
              <div className="obs-badge-label">Redis Cache</div>
              <div className="obs-badge-value mono-text">{redisUp ? 'Connected' : 'Unavailable'}</div>
            </div>
          </div>
          <div className="obs-status-badge obs-up">
            <span className="dot" style={{ background: 'var(--success)', boxShadow: '0 0 8px var(--success)' }} />
            <div>
              <div className="obs-badge-label">FastAPI Backend</div>
              <div className="obs-badge-value mono-text">Online</div>
            </div>
          </div>
          <div className="obs-status-badge obs-neutral">
            <span style={{ fontSize: '1.2rem' }}>📊</span>
            <div>
              <div className="obs-badge-label">Grafana Dashboard</div>
              <div className="obs-badge-value">
                <a
                  href="http://localhost:3000"
                  target="_blank"
                  rel="noopener noreferrer"
                  style={{ color: 'var(--accent-soft)', textDecoration: 'underline' }}
                >
                  Open → :3000
                </a>
              </div>
            </div>
          </div>
        </div>

        {/* Cache KPIs */}
        {cacheError && <p className="error-text" style={{ margin: '1rem 0 0' }}>{cacheError}</p>}

        {cache && (
          <>
            <div className="kpi-grid" style={{ marginTop: '1.25rem' }}>
              <KpiCard
                label="Cache Hits"
                value={formatNumber(cache.hits)}
                hint="Requests served from Redis"
              />
              <KpiCard
                label="Cache Misses"
                value={formatNumber(cache.misses)}
                hint="Forwarded to origin"
              />
              <KpiCard
                label="Hit Ratio"
                value={`${cache.hit_ratio}%`}
                hint={`${formatNumber(cache.total_requests)} total requests`}
              />
              <KpiCard
                label="Cache Effectiveness"
                value={effectiveness}
                hint={hitRatio >= 80 ? 'Target met' : 'Target: ≥ 80%'}
              />
            </div>

            {/* Hit ratio bar */}
            <div style={{ margin: '1rem 0' }}>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '0.4rem' }}>
                Cache hit ratio — target ≥ 80%
              </div>
              <div className="load-bar" style={{ height: '10px', borderRadius: '999px' }}>
                <div
                  className="load-fill"
                  style={{
                    width: `${Math.min(hitRatio, 100)}%`,
                    background:
                      hitRatio >= 80 ? 'var(--success)'
                      : hitRatio >= 50 ? 'var(--warning)'
                      : 'var(--error)',
                    borderRadius: '999px',
                    transition: 'width 0.4s ease',
                  }}
                />
              </div>
            </div>
          </>
        )}

        {/* Prometheus link */}
        <div className="obs-prometheus-row">
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
            🔍 Raw Prometheus metrics:
          </span>
          <a
            href="http://localhost:8000/metrics"
            target="_blank"
            rel="noopener noreferrer"
            className="obs-link"
          >
            localhost:8000/metrics ↗
          </a>
          <a
            href="http://localhost:9090"
            target="_blank"
            rel="noopener noreferrer"
            className="obs-link"
          >
            Prometheus UI ↗
          </a>
        </div>

        {/* Cache management controls */}
        <div className="obs-controls">
          <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)', margin: '0 0 0.75rem' }}>
            Cache invalidation — evicts cached responses so the next request fetches fresh data from origin.
          </p>
          <div className="actions" style={{ flexWrap: 'wrap' }}>
            {['analytics', 'capacity', 'search', 'interview'].map((mod) => (
              <button
                key={mod}
                className="ghost-btn"
                style={{ fontSize: '0.8rem', padding: '0.45rem 0.8rem' }}
                disabled={invalidating}
                onClick={() => handleInvalidate(mod)}
              >
                Flush {mod}
              </button>
            ))}
            <button
              className="ghost-btn"
              style={{ fontSize: '0.8rem', padding: '0.45rem 0.8rem', borderColor: '#ef4444', color: '#f87171' }}
              disabled={invalidating}
              onClick={() => handleInvalidate('all')}
            >
              Flush ALL
            </button>
            <button
              className="ghost-btn"
              style={{ fontSize: '0.8rem', padding: '0.45rem 0.8rem' }}
              onClick={handleResetMetrics}
            >
              Reset Metrics
            </button>
          </div>
          {resetMsg && (
            <p style={{ color: '#4ade80', fontSize: '0.85rem', marginTop: '0.5rem' }}>{resetMsg}</p>
          )}
        </div>
      </Card>

      {/* ── Observability stack explainer ────────────────────────────────── */}
      <Card title="Observability Stack" subtitle="What is being measured and why.">
        <div className="notes">
          <p>
            <strong>Prometheus metrics (GET /metrics).</strong> The backend
            exposes a Prometheus text-format endpoint scraped every 15 s.
            All metrics are prefixed <code>scalelens_</code> and cover HTTP
            request count, latency histograms (P50/P95/P99), error rate,
            module-specific execution times, and Redis cache counters.
          </p>
          <p>
            <strong>PrometheusMiddleware.</strong> A single ASGI middleware
            intercepts 100% of HTTP requests and records method, route
            template, status code, and wall-clock latency — without touching
            any individual route handler.
          </p>
          <p>
            <strong>Module histograms.</strong> Search query/index-build,
            capacity forecast, and failure simulation latency are measured
            at the service call level, excluding Redis overhead. This lets
            Grafana show the true origin computation cost separately from
            cache-hit latency.
          </p>
          <p>
            <strong>Grafana dashboard.</strong> A prebuilt dashboard at
            <code> :3000</code> shows 12 panels: requests/sec, P95 latency,
            error-rate gauge, search performance, cache hit ratio, Redis
            status, forecast execution time, and failure sim throughput. It
            auto-provisions on first boot — no manual setup required.
          </p>
        </div>
      </Card>
    </div>
  )
}
