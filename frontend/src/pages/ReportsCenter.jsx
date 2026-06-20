import { useState, useEffect } from 'react'
import Card from '../components/Card.jsx'
import KpiCard from '../components/KpiCard.jsx'
import { api } from '../api/client.js'

export default function ReportsCenter() {
  const [reports, setReports] = useState([])
  const [stats, setStats] = useState(null)
  const [filter, setFilter] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [actionLoading, setActionLoading] = useState(null)

  const fetchData = async () => {
    try {
      setLoading(true)
      const [reportsData, statsData] = await Promise.all([
        api.listReports(),
        api.getReportStats()
      ])
      setReports(reportsData)
      setStats(statsData)
      setError(null)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchData()
  }, [])

  const handleDownload = async (report) => {
    try {
      setActionLoading(`download-${report.report_id}`)
      await api.downloadReport(report.report_id, report.file_name)
      // Refresh stats to update download count
      const statsData = await api.getReportStats()
      setStats(statsData)
      const reportsData = await api.listReports()
      setReports(reportsData)
    } catch (err) {
      alert(`Download failed: ${err.message}`)
    } finally {
      setActionLoading(null)
    }
  }

  const handleDelete = async (reportId) => {
    if (!window.confirm('Are you sure you want to delete this report?')) return
    try {
      setActionLoading(`delete-${reportId}`)
      await api.deleteReport(reportId)
      await fetchData()
    } catch (err) {
      alert(`Delete failed: ${err.message}`)
      setActionLoading(null)
    }
  }

  const formatSize = (bytes) => {
    if (!bytes) return '0 B'
    const k = 1024
    const sizes = ['B', 'KB', 'MB', 'GB']
    const i = Math.floor(Math.log(bytes) / Math.log(k))
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
  }

  const filteredReports = reports.filter(r => filter === 'all' || r.report_type === filter)

  return (
    <div>
      <h1>📄 Reports Center</h1>
      <p style={{ color: 'var(--text-muted)', marginTop: '-0.25rem' }}>
        Manage, download, and analyze your generated engineering reports.
      </p>

      {error && <Card><p className="error-text">Error: {error}</p></Card>}

      <div className="kpi-grid" style={{ marginBottom: '2rem' }}>
        <KpiCard label="Total Reports" value={stats?.total_reports || 0} />
        <KpiCard label="Total Downloads" value={stats?.total_downloads || 0} />
        <KpiCard label="Storage Used" value={`${stats?.storage_used_mb || 0} MB`} />
        <KpiCard label="Latest Report" value={stats?.latest_report ? stats.latest_report.report_type : 'None'} />
      </div>

      <Card title="Generated Reports">
        <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '1rem' }}>
          <select 
            value={filter} 
            onChange={e => setFilter(e.target.value)}
            style={{ padding: '0.6rem', borderRadius: '8px', background: 'rgba(0,0,0,0.2)', color: 'var(--text)', border: '1px solid var(--border)', outline: 'none' }}
          >
            <option value="all">All Modules</option>
            <option value="capacity">Capacity</option>
            <option value="search">Search</option>
            <option value="failure">Failure</option>
            <option value="benchmark">Benchmark</option>
            <option value="architecture">Architecture</option>
          </select>
        </div>

        {loading ? (
          <div style={{ textAlign: 'center', padding: '2rem' }}>Loading reports...</div>
        ) : filteredReports.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>
            No reports found for this filter. Generate reports from the respective modules.
          </div>
        ) : (
          <div className="bm-table-wrap">
            <table className="bm-table">
              <thead>
                <tr>
                  <th>Type</th>
                  <th>File Name</th>
                  <th>Created Date</th>
                  <th>Size</th>
                  <th>Downloads</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredReports.map(report => (
                  <tr key={report.report_id}>
                    <td><span className={`bm-method bm-method-get`} style={{ textTransform: 'capitalize' }}>{report.report_type}</span></td>
                    <td className="bm-ep-name mono-text">{report.file_name}</td>
                    <td className="mono-text">{new Date(report.created_at).toLocaleString()}</td>
                    <td className="mono-text">{formatSize(report.size_bytes)}</td>
                    <td className="mono-text">{report.download_count}</td>
                    <td>
                      <div style={{ display: 'flex', gap: '0.5rem' }}>
                        <button 
                          className="ghost-btn"
                          style={{ padding: '0.35rem 0.75rem', fontSize: '0.8rem' }}
                          disabled={actionLoading === `download-${report.report_id}`}
                          onClick={() => handleDownload(report)}
                        >
                          {actionLoading === `download-${report.report_id}` ? '...' : 'Download'}
                        </button>
                        <button 
                          className="ghost-btn"
                          disabled={actionLoading === `delete-${report.report_id}`}
                          onClick={() => handleDelete(report.report_id)}
                          style={{ padding: '0.35rem 0.75rem', fontSize: '0.8rem', borderColor: 'var(--error)', color: 'var(--error)' }}
                        >
                          {actionLoading === `delete-${report.report_id}` ? '...' : 'Delete'}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  )
}
