import { useTheme } from '../theme/ThemeContext.jsx'

// Sticky top bar with title and theme toggle.
export default function Header() {
  const { theme, toggleTheme } = useTheme()
  return (
    <header className="header">
      <div className="header-titles">
        <div className="header-logo-mobile">
          <span className="sidebar-logo">SL</span>
        </div>
        <div className="header-text">
          <h3>Distributed Systems Console</h3>
          <span className="header-sub mono-text">sc-node-1 • us-east</span>
        </div>
      </div>
      <div className="header-actions">
        <button className="primary-btn header-cta">Scale to 100M</button>
        <button
          className="theme-toggle"
          onClick={toggleTheme}
          aria-label="Toggle theme"
        >
          {theme === 'dark' ? '\u2600 Light' : '\u263E Dark'}
        </button>
      </div>
    </header>
  )
}
