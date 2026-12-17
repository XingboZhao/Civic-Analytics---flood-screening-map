import { useState } from 'react';
import FloodMeter from './FloodMeter.jsx';

function DetailPhoto({ selection }) {
  const [failed, setFailed] = useState(false);
  if (!selection.imageUrl || failed) return null;
  return (
    <img
      className="site-photo detail-photo"
      src={selection.imageUrl}
      alt={selection.title}
      onError={() => setFailed(true)}
    />
  );
}

export default function DetailCard({ selection, onClose, onExplorePilot }) {
  if (!selection) {
    return (
      <section className="panel-section detail-card empty" aria-label="Feature details">
        <h2>Feature details</h2>
        <p>Click a highlighted neighborhood, park, site, flood area, or hub marker to read its details here.</p>
      </section>
    );
  }

  return (
    <section className="panel-section detail-card" aria-label="Feature details">
      <div className="detail-heading">
        <div>
          <p className="badge">{selection.badge}</p>
          <h2>{selection.title}</h2>
        </div>
        <button className="icon-button" type="button" onClick={onClose} aria-label="Close details">
          ×
        </button>
      </div>

      <DetailPhoto key={selection.imageUrl || selection.title} selection={selection} />

      <FloodMeter impact={selection.floodImpact} />

      {selection.rows?.length ? (
        <dl className="detail-rows">
          {selection.rows
            .filter((item) => item.value && item.value !== 'Not listed')
            .map((item) => (
              <div key={`${item.label}-${item.value}`}>
                <dt>{item.label}</dt>
                <dd>{item.value}</dd>
              </div>
            ))}
        </dl>
      ) : null}

      {selection.note ? <p className="detail-note">{selection.note}</p> : null}

      {selection.links?.length ? (
        <p className="detail-links">
          {selection.links.map((link) => (
            <a key={link.href} href={link.href} target="_blank" rel="noreferrer">
              {link.label}
            </a>
          ))}
        </p>
      ) : null}

      {selection.action === 'pilot' ? (
        <button className="primary-inline" type="button" onClick={onExplorePilot}>
          Explore Brownsville Pilot →
        </button>
      ) : null}
    </section>
  );
}
