import './ProjectionTimeline.css';
import { formatNumber } from '../utils/format.js';

const usd = (n) => `$${formatNumber(Math.round(n))}`;

export default function ProjectionTimeline({ series }) {
  if (!series || series.length === 0) return null;

  return (
    <div className="projection-timeline">
      {series.map((item, i) => (
        <div className="timeline-node" key={item.label}>
          <div className="timeline-marker">
            <div className="timeline-dot"></div>
            {i < series.length - 1 && <div className="timeline-line"></div>}
          </div>
          <div className="timeline-content">
            <h4 className="timeline-label">{item.label}</h4>
            <div className="timeline-metrics">
              <div className="timeline-metric">
                <span className="timeline-metric-lbl">Storage</span>
                <span className="timeline-metric-val mono-text">{formatNumber(Math.round(item.storage))} GB</span>
              </div>
              <div className="timeline-metric">
                <span className="timeline-metric-lbl">Nodes</span>
                <span className="timeline-metric-val mono-text">{item.nodes}</span>
              </div>
              <div className="timeline-metric">
                <span className="timeline-metric-lbl">Cost</span>
                <span className="timeline-metric-val mono-text">{usd(item.cost)}</span>
              </div>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
