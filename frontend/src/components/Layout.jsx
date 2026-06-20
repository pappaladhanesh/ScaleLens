import Sidebar from './Sidebar.jsx'
import Header from './Header.jsx'
import './layout.css'

// Persistent shell: fixed sidebar + sticky header + scrollable content.
export default function Layout({ children }) {
  return (
    <div className="app-shell">
      <Sidebar />
      <div className="app-main">
        <Header />
        <main className="app-content fade-in">{children}</main>
      </div>
    </div>
  )
}
