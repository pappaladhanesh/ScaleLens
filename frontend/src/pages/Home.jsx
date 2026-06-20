import { Link } from 'react-router-dom'
import Card from '../components/Card.jsx'
import ArchitectureDiagram from '../components/ArchitectureDiagram.jsx'

const MODULES = [
  {
    to: '/data-distribution',
    icon: '🗂',
    title: 'Data Distribution',
    desc: 'Distribute records across nodes with consistent hashing. Visualize virtual nodes and shard placement.',
    ready: true,
    color: '#2563eb',
    tag: 'Consistent Hashing',
  },
  {
    to: '/search',
    icon: '🔍',
    title: 'Search Engine',
    desc: 'Build inverted indexes and benchmark indexed vs full-scan query latency side by side.',
    ready: true,
    color: '#7c3aed',
    tag: 'Inverted Index',
  },
  {
    to: '/failure',
    icon: '🛡',
    title: 'Failure Simulator',
    desc: 'Fail nodes and watch shards failover to surviving replicas. Track availability in real time.',
    ready: true,
    color: '#ef4444',
    tag: 'Fault Tolerance',
  },
  {
    to: '/capacity',
    icon: '📈',
    title: 'Capacity Planner',
    desc: 'Project storage, throughput, nodes, and monthly cost across 3, 6, and 12-month horizons.',
    ready: true,
    color: '#10b981',
    tag: 'Infrastructure Forecasting',
  },
  {
    to: '/interview',
    icon: '🎙',
    title: 'Interview Mode',
    desc: 'System-design interview answers for every architectural decision in ScaleLens.',
    ready: true,
    color: '#f59e0b',
    tag: '9 Topics · ~15 min',
  },
  {
    to: '/benchmarks',
    icon: '⚡',
    title: 'Benchmarks',
    desc: 'Locust load test results — throughput, P95 latency, error rate, and auto-generated scaling advice.',
    ready: true,
    color: '#06b6d4',
    tag: 'Locust Load Testing',
  },
]

export default function Home() {
  return (
    <div>
      <div className="hero">
        <div className="hero-badge mono-text">Scale to 100M users</div>
        <h1>ScaleLens</h1>
        <p className="hero-sub">
          Visualize how distributed systems store, index, query, and scale data —
          an interactive engineering platform built for production-grade insight.
        </p>
      </div>

      <Card title="Reference Architecture" subtitle="How requests flow through the simulated cluster.">
        <ArchitectureDiagram />
      </Card>

      <div className="module-grid">
        {MODULES.map((m) => (
          <Link
            key={m.to}
            to={m.to}
            className={`module-card${m.ready ? '' : ' disabled'}`}
            style={{ '--module-accent': m.color }}
          >
            <div className="module-card-top">
              <span className="module-card-icon" style={{ color: m.color }}>{m.icon}</span>
              <span className="module-card-tag mono-text">{m.tag}</span>
            </div>
            <div className="module-card-body">
              <h4>{m.title}</h4>
              <p>{m.desc}</p>
            </div>
            <span className="module-card-cta" style={{ color: m.color }}>
              {m.ready ? 'Open →' : 'Coming soon'}
            </span>
          </Link>
        ))}
      </div>
    </div>
  )
}
