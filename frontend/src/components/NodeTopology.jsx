import './NodeTopology.css'

const STATUS_COLOR = {
  healthy: 'var(--success)',
  degraded: 'var(--warning)',
  offline: 'var(--error)',
}

export default function NodeTopology({ nodes, selected, onSelect }) {
  if (!nodes || nodes.length === 0) return null;

  return (
    <div className="node-topology-grid" role="grid" aria-label="Cluster node topology">
      {nodes.map((node, i) => {
        const isSelected = node.name === selected;
        const color = STATUS_COLOR[node.status] || 'var(--accent)';
        const pShards = node.primary_shards;
        const rShards = node.replica_shards;
        
        return (
          <div
            key={node.name}
            className={`topology-node-card ${isSelected ? 'selected' : ''} status-${node.status}`}
            onClick={() => onSelect(node.name)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                onSelect(node.name);
              }
            }}
            role="button"
            tabIndex="0"
          >
            <div className="node-card-header">
              <div className="node-status-indicator" style={{ backgroundColor: color }}>
                {node.status !== 'offline' && <div className="node-status-pulse" style={{ backgroundColor: color }}></div>}
              </div>
              <span className="node-name mono-text">{node.name.replace('Node ', 'N')}</span>
            </div>
            <div className="node-card-body">
              <div className="shard-count">
                <span className="shard-val mono-text">{pShards}</span>
                <span className="shard-lbl">P</span>
              </div>
              <div className="shard-count">
                <span className="shard-val mono-text">{rShards}</span>
                <span className="shard-lbl">R</span>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
