import { useState, useEffect } from 'react'
import Card from '../components/Card.jsx'
import { api } from '../api/client.js'

// Icon map for section headings (falls back to a default if not set by backend)
const SECTION_ICONS = {
  'Architecture Overview':  '🏗',
  'Consistent Hashing':     '🔄',
  'Virtual Nodes':          '⚡',
  'Replication':            '🧩',
  'Sharding':               '🗂',
  'Search Engine Design':   '🔍',
  'Failure Recovery':       '🛡',
  'Capacity Planning':      '📈',
  'System Tradeoffs':       '⚖',
}

// Sidebar quick-nav labels
const NAV_LABELS = Object.keys(SECTION_ICONS)

function SectionCard({ section, index, activeId, onClick }) {
  const id = `section-${index}`
  const isActive = activeId === id
  return (
    <Card className={`interview-section${isActive ? ' interview-section--active' : ''}`}>
      <div className="interview-section-head" id={id} onClick={() => onClick(id)}>
        <span className="interview-section-icon">
          {section.icon || SECTION_ICONS[section.heading] || '📌'}
        </span>
        <h2 className="interview-section-title">{section.heading}</h2>
        <span className="interview-section-index mono-text">#{String(index + 1).padStart(2, '0')}</span>
      </div>
      <p className="interview-section-body">{section.content}</p>
    </Card>
  )
}

export default function InterviewMode() {
  const [data, setData]       = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError]     = useState('')
  const [activeId, setActiveId] = useState('')
  const [copied, setCopied]   = useState(false)
  const [reportLoading, setReportLoading] = useState(false)
  const [readProgress, setReadProgress] = useState(0)

  useEffect(() => {
    api.getInterviewExplanation()
      .then(setData)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [])

  // Track scroll progress
  useEffect(() => {
    const handleScroll = () => {
      const el = document.documentElement
      const scrolled = el.scrollTop || document.body.scrollTop
      const total = el.scrollHeight - el.clientHeight
      setReadProgress(total > 0 ? Math.round((scrolled / total) * 100) : 0)
    }
    window.addEventListener('scroll', handleScroll, { passive: true })
    return () => window.removeEventListener('scroll', handleScroll)
  }, [])

  const scrollTo = (id) => {
    setActiveId(id)
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  const copyAll = () => {
    if (!data) return
    const text = data.sections
      .map((s, i) => `${i + 1}. ${s.heading}\n\n${s.content}`)
      .join('\n\n---\n\n')
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    })
  }

  const handleGenerateReport = async () => {
    if (!data) return
    setReportLoading(true)
    try {
      const res = await api.generateReport('architecture', data)
      if (res.success) {
        alert('Report generated successfully! Check the Reports Center to download it.')
      }
    } catch (err) {
      alert(`Failed to generate report: ${err.message}`)
    } finally {
      setReportLoading(false)
    }
  }

  // Estimate reading time (avg 200 wpm)
  const wordCount = data?.sections?.reduce((acc, s) => acc + s.content.split(' ').length, 0) || 0
  const readTime = Math.ceil(wordCount / 200)

  return (
    <div>
      {/* Reading progress bar */}
      <div className="interview-progress-bar">
        <div className="interview-progress-fill" style={{ width: `${readProgress}%` }} />
      </div>

      {/* Page header */}
      <div className="hero">
        <h1>🎙 Interview Mode</h1>
        <p className="hero-sub">
          System-design interview answers for every architectural decision in ScaleLens.
          {data && <span className="interview-meta mono-text"> · {data.sections.length} topics · ~{readTime} min read</span>}
        </p>
      </div>

      {/* Loading state */}
      {loading && (
        <Card>
          <div className="interview-loading">
            <div className="interview-spinner" />
            <span>Loading architecture explanation…</span>
          </div>
        </Card>
      )}

      {/* Error state */}
      {error && (
        <Card>
          <p className="error-text">⚠ {error}</p>
        </Card>
      )}

      {/* Content */}
      {data && (
        <div className="interview-layout">

          {/* Left: quick-nav */}
          <aside className="interview-nav">
            <div className="interview-nav-inner">
              <p className="interview-nav-label">JUMP TO</p>
              {data.sections.map((s, i) => (
                <button
                  key={i}
                  className={`interview-nav-item${activeId === `section-${i}` ? ' interview-nav-item--active' : ''}`}
                  onClick={() => scrollTo(`section-${i}`)}
                >
                  <span>{SECTION_ICONS[s.heading] || '📌'}</span>
                  <span>{s.heading}</span>
                </button>
              ))}
              <div className="interview-nav-progress">
                <span className="interview-nav-label">PROGRESS</span>
                <div className="interview-nav-bar">
                  <div className="interview-nav-bar-fill" style={{ width: `${readProgress}%` }} />
                </div>
                <span className="mono-text" style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>{readProgress}%</span>
              </div>
            </div>
          </aside>

          {/* Right: sections */}
          <div className="interview-content">
            {/* Intro banner */}
            <div className="interview-banner fade-in">
              <div className="interview-banner-left">
                <h3>{data.title}</h3>
                <p>{data.subtitle}</p>
              </div>
              <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                <button
                  className="ghost-btn interview-copy-btn"
                  onClick={copyAll}
                >
                  {copied ? '✓ Copied!' : '📋 Copy All'}
                </button>
                <button
                  className="primary-btn"
                  onClick={handleGenerateReport}
                  disabled={reportLoading}
                >
                  {reportLoading ? 'Generating PDF...' : '📄 Generate PDF Report'}
                </button>
              </div>
            </div>

            {/* Section cards */}
            {data.sections.map((section, i) => (
              <div key={i} className="fade-in" style={{ animationDelay: `${i * 0.06}s` }}>
                <SectionCard
                  section={section}
                  index={i}
                  activeId={activeId}
                  onClick={setActiveId}
                />
              </div>
            ))}

            {/* Footer note */}
            <Card className="interview-footer-card">
              <p className="interview-footer-text">
                <strong>Pro tip:</strong> In a real system design interview, structure
                your answer the same way — start with a brief overview, then go deep on
                each component, and always close with trade-offs. Interviewers want to
                see that you understand <em>why</em> each choice was made, not just
                <em> what</em> was chosen.
              </p>
            </Card>
          </div>
        </div>
      )}
    </div>
  )
}
