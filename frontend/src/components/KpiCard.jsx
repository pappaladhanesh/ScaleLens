import { memo } from 'react';

// Compact KPI tile for analytics / overview metrics.
const KpiCard = memo(function KpiCard({ label, value, hint }) {
  return (
    <div className="kpi-card">
      <span className="kpi-label">{label}</span>
      <span className="kpi-value mono-text">{value}</span>
      {hint && <span className="kpi-hint">{hint}</span>}
    </div>
  )
});

export default KpiCard;
