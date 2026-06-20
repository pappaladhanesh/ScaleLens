// Thin fetch wrapper around the ScaleLens backend REST API.
// The base URL is injected at build time via VITE_API_BASE_URL.

const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api'

async function request(path, options = {}) {
  const controller = new AbortController()
  const timeoutId = setTimeout(() => controller.abort(), 15000)

  try {
    const method = options.method || 'GET'
    const headers = { 'X-API-Key': 'scalelens-secret-key' }
    if (method !== 'GET') {
      headers['Content-Type'] = 'application/json'
    }

    const res = await fetch(`${BASE_URL}${path}`, {
      signal: controller.signal,
      ...options,
      headers: { ...headers, ...options.headers },
    })

    clearTimeout(timeoutId)

    if (!res.ok) {
      const detail = await res.text()
      throw new Error(`API ${res.status}: ${detail}`)
    }
    return res.json()
  } catch (error) {
    clearTimeout(timeoutId)
    if (error.name === 'AbortError') {
      throw new Error('Request timed out after 15 seconds')
    }
    throw error
  }
}

export const api = {
  simulateDistribution: (payload) =>
    request('/distribution/simulate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getAnalyticsOverview: () => request('/analytics/overview'),
  buildIndex: (payload) =>
    request('/search/index', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  searchQuery: (payload) =>
    request('/search/query', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  createCluster: (payload) =>
    request('/failure/cluster', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  simulateFailure: (payload) =>
    request('/failure/simulate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  simulateRandomFailure: (payload) =>
    request('/failure/simulate/random', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  recoverNode: (payload) =>
    request('/failure/recover', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  capacityForecast: (payload) =>
    request('/capacity/forecast', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  capacityRecommend: (payload) =>
    request('/capacity/recommend', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  capacityHistory: () => request('/capacity/history'),
  health: () => request('/health'),
  getInterviewExplanation: () => request('/interview/explanation'),
  // ── Cache management ───────────────────────────────────────────────────────
  getCacheStats: () => request('/cache/stats'),
  invalidateCache: (module = 'all') =>
    request(`/cache/invalidate?module=${module}`, { method: 'DELETE' }),
  resetCacheMetrics: () =>
    request('/cache/metrics/reset', { method: 'POST' }),
  // ── Observability ──────────────────────────────────────────────────────────
  getHealth: () => request('/health'),
  // ── Benchmarks ─────────────────────────────────────────────────────────────
  // GET /api/benchmarks/latest — latest run + trend vs previous + recommendations
  getBenchmarkLatest: () => request('/benchmarks/latest'),
  // GET /api/benchmarks/history?limit=N — last N runs for trend charts
  getBenchmarkHistory: (limit = 10) => request(`/benchmarks/history?limit=${limit}`),
  // POST /api/benchmarks/store — called by Locust on_test_stop hook (not from UI)
  storeBenchmark: (payload) =>
    request('/benchmarks/store', { method: 'POST', body: JSON.stringify(payload) }),
  // ── Reports ────────────────────────────────────────────────────────────────
  generateReport: (module, payload) =>
    request(`/reports/generate/${module}`, { method: 'POST', body: JSON.stringify({ payload }) }),
  listReports: () => request('/reports'),
  getReportStats: () => request('/reports/stats'),
  deleteReport: (reportId) => request(`/reports/${reportId}`, { method: 'DELETE' }),
  downloadReport: async (reportId, fileName) => {
    const res = await fetch(`${BASE_URL}/reports/${reportId}/download`, {
      headers: { 'X-API-Key': 'scalelens-secret-key' }
    })
    if (!res.ok) throw new Error('Failed to download report')
    const blob = await res.blob()
    const url = window.URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = fileName || `report_${reportId}.pdf`
    document.body.appendChild(a)
    a.click()
    window.URL.revokeObjectURL(url)
    a.remove()
  },
}
