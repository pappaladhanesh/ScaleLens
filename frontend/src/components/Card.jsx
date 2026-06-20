import { memo } from 'react';

// Reusable elevated surface used throughout the dashboard.
const Card = memo(function Card({ title, subtitle, children, className = '' }) {
  return (
    <section className={`card ${className}`}>
      {(title || subtitle) && (
        <div className="card-head">
          {title && <h4>{title}</h4>}
          {subtitle && <p className="card-sub">{subtitle}</p>}
        </div>
      )}
      {children}
    </section>
  )
});

export default Card;
