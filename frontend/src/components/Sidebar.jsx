import { NavLink } from 'react-router-dom'

// Sidebar navigation. Items marked `ready: false` are upcoming modules.
const NAV = [
  { to: '/', label: 'Home', icon: '\u2302', ready: true },
  { to: '/data-distribution', label: 'Data Distribution', icon: '\u2637', ready: true },
  { to: '/analytics', label: 'Analytics', icon: '\u2206', ready: true },
  { to: '/search', label: 'Search Engine', icon: '\u26B2', ready: true },
  { to: '/failure', label: 'Failure Simulator', icon: '\u26A0', ready: true },
  { to: '/capacity', label: 'Capacity Planner', icon: '\u2211', ready: true },
  { to: '/interview', label: 'Interview Mode',  icon: '🎙', ready: true },
  { to: '/benchmarks', label: 'Benchmarks',      icon: '⚡', ready: true },
  { to: '/reports', label: 'Reports Center',     icon: '📄', ready: true },
]

export default function Sidebar() {
  return (
    <>
      {/* Desktop Sidebar */}
      <aside className="sidebar desktop-only">
        <div className="sidebar-brand">
          <span className="sidebar-logo">SL</span>
          <span className="sidebar-title">ScaleLens</span>
        </div>
        <nav className="sidebar-nav">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) =>
                `sidebar-link${isActive ? ' active' : ''}`
              }
            >
              <span className="sidebar-icon">{item.icon}</span>
              <span>{item.label}</span>
              {!item.ready && <span className="sidebar-badge">soon</span>}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-footer">v1.3 · Redis · Prometheus · Locust</div>
      </aside>

      {/* Mobile Bottom Navigation */}
      <nav className="bottom-nav mobile-only">
        <NavLink to="/data-distribution" className={({ isActive }) => `bottom-nav-item${isActive ? ' active' : ''}`}>
          <span className="bottom-nav-icon">☷</span>
          <span className="bottom-nav-label">Data</span>
        </NavLink>
        <NavLink to="/search" className={({ isActive }) => `bottom-nav-item${isActive ? ' active' : ''}`}>
          <span className="bottom-nav-icon">⚲</span>
          <span className="bottom-nav-label">Search</span>
        </NavLink>
        <NavLink to="/failure" className={({ isActive }) => `bottom-nav-item${isActive ? ' active' : ''}`}>
          <span className="bottom-nav-icon">⚠</span>
          <span className="bottom-nav-label">Fail</span>
        </NavLink>
        <NavLink to="/capacity" className={({ isActive }) => `bottom-nav-item${isActive ? ' active' : ''}`}>
          <span className="bottom-nav-icon">∑</span>
          <span className="bottom-nav-label">Plan</span>
        </NavLink>
      </nav>
    </>
  )
}
