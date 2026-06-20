import './QueryPipeline.css';

export default function QueryPipeline({ comparison }) {
  if (!comparison) return null;

  // Mock stage latencies based on total indexed latency
  const totalLatency = comparison.indexed.latency_ms;
  const stages = [
    { name: 'Client Request', latency: (totalLatency * 0.1).toFixed(2), icon: '🌐' },
    { name: 'API Gateway', latency: (totalLatency * 0.15).toFixed(2), icon: '⚙️' },
    { name: 'Inverted Index', latency: (totalLatency * 0.4).toFixed(2), icon: '🗂️' },
    { name: 'Shard Fetch', latency: (totalLatency * 0.25).toFixed(2), icon: '💾' },
    { name: 'Result Assembly', latency: (totalLatency * 0.1).toFixed(2), icon: '✅' },
  ];

  return (
    <div className="query-pipeline">
      <div className="pipeline-track"></div>
      <div className="pipeline-stages">
        {stages.map((stage, i) => (
          <div className="pipeline-stage" key={i}>
            <div className="stage-icon">{stage.icon}</div>
            <div className="stage-info">
              <span className="stage-name">{stage.name}</span>
              <span className="stage-latency mono-text">{stage.latency} ms</span>
            </div>
            {i < stages.length - 1 && <div className="stage-arrow">→</div>}
          </div>
        ))}
      </div>
    </div>
  );
}
