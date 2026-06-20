// Lightweight SVG architecture diagram: client -> load balancer -> nodes -> storage.
// Pure SVG keeps it dependency-free and theme-aware via currentColor.
export default function ArchitectureDiagram() {
  return (
    <svg viewBox="0 0 760 220" className="arch-diagram" role="img"
         aria-label="Client to load balancer to nodes to storage">
      <defs>
        <marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="3"
                orient="auto" markerUnits="strokeWidth">
          <path d="M0,0 L6,3 L0,6 Z" fill="var(--accent)" />
        </marker>
        <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="3" result="blur" />
          <feComposite in="SourceGraphic" in2="blur" operator="over" />
        </filter>
        <linearGradient id="lineGrad" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.4" />
          <stop offset="100%" stopColor="var(--accent)" stopOpacity="1" />
        </linearGradient>
      </defs>

      {/* Client */}
      <g>
        <rect x="20" y="85" width="110" height="50" rx="8"
              fill="rgba(255, 255, 255, 0.03)" stroke="var(--border)" />
        <text x="75" y="115" textAnchor="middle" fill="var(--text)" fontSize="14" fontWeight="500">Client</text>
      </g>
      <line x1="130" y1="110" x2="185" y2="110" stroke="url(#lineGrad)"
            strokeWidth="2" markerEnd="url(#arrow)" filter="url(#glow)" />

      {/* Load balancer */}
      <g>
        <rect x="190" y="85" width="130" height="50" rx="8"
              fill="rgba(37, 99, 235, 0.1)" stroke="var(--accent)" filter="url(#glow)" />
        <text x="255" y="115" textAnchor="middle" fill="var(--text)" fontSize="13" fontWeight="600" className="mono-text">LB / API</text>
      </g>

      {/* Nodes */}
      {[40, 110, 180].map((y, i) => (
        <g key={i}>
          <path d={`M 320 110 C 370 110, 370 ${y + 20}, 435 ${y + 20}`} fill="none" stroke="url(#lineGrad)"
                strokeWidth="2" markerEnd="url(#arrow)" filter="url(#glow)" />
          <rect x="440" y={y} width="120" height="40" rx="8"
                fill="var(--bg-elevated)" stroke="var(--border)" />
          <circle cx="455" cy={y + 20} r="4" fill="var(--success)" />
          <text x="505" y={y + 25} textAnchor="middle" fill="var(--text)" fontSize="13" className="mono-text">
            {`node-0${i + 1}`}
          </text>
        </g>
      ))}

      {/* Storage */}
      {[40, 110, 180].map((y, i) => (
        <g key={i}>
          <line x1="560" y1={y + 20} x2="625" y2={y + 20} stroke="url(#lineGrad)"
                strokeWidth="2" markerEnd="url(#arrow)" filter="url(#glow)" />
          <rect x="630" y={y} width="110" height="40" rx="6"
                fill="rgba(255, 255, 255, 0.05)" stroke="var(--border)" />
          <text x="685" y={y + 25} textAnchor="middle" fill="var(--text-muted)" fontSize="12" className="mono-text">
            {`shard-${['A','B','C'][i]}`}
          </text>
        </g>
      ))}
    </svg>
  )
}
