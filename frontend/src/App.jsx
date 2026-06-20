import { Routes, Route } from 'react-router-dom'
import Layout from './components/Layout.jsx'
import Home from './pages/Home.jsx'
import DataDistribution from './pages/DataDistribution.jsx'
import SearchEngine from './pages/SearchEngine.jsx'
import FailureSimulator from './pages/FailureSimulator.jsx'
import CapacityPlanner from './pages/CapacityPlanner.jsx'
import Analytics from './pages/Analytics.jsx'
import InterviewMode from './pages/InterviewMode.jsx'
import BenchmarkDashboard from './pages/BenchmarkDashboard.jsx'
import ReportsCenter from './pages/ReportsCenter.jsx'

// Central route table. Modules not yet built render a ComingSoon stub so the
// sidebar navigation stays consistent across phases.
export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/data-distribution" element={<DataDistribution />} />
        <Route path="/analytics" element={<Analytics />} />
        <Route path="/search" element={<SearchEngine />} />
        <Route path="/failure" element={<FailureSimulator />} />
        <Route path="/capacity" element={<CapacityPlanner />} />
        <Route path="/interview" element={<InterviewMode />} />
        <Route path="/benchmarks" element={<BenchmarkDashboard />} />
        <Route path="/reports" element={<ReportsCenter />} />
        <Route path="*" element={
          <div style={{ padding: '3rem', textAlign: 'center', color: 'var(--text-muted)' }}>
            <h2>404 - Not Found</h2>
            <p>The requested module does not exist.</p>
          </div>
        } />
      </Routes>
    </Layout>
  )
}
