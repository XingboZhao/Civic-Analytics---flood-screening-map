import { useEffect } from 'react';

const STEPS = [
  {
    n: '1',
    title: 'Citywide',
    text: "Compare NYC's 5 shortlisted flood-vulnerable neighborhoods.",
  },
  {
    n: '2',
    title: 'Brownsville Pilot',
    text: 'Zoom into the 7 public candidate sites and toggle flood/green-infrastructure layers.',
  },
  {
    n: '3',
    title: 'Site Details',
    text: 'Click any red or orange circle to see photos, costs, and recommended interventions.',
  },
];

const GLOSSARY = [
  {
    term: 'Shortlisted',
    text: 'The 5 NYC neighborhoods with the most flood-exposed public sites.',
  },
  {
    term: 'Cloudburst Hub',
    text: "NYC DEP's program designing streets and parks to absorb extreme rainstorms.",
  },
  {
    term: 'COLP',
    text: 'City-Owned and Leased Property (public land where the city can build faster).',
  },
  {
    term: 'NTA',
    text: "Neighborhood Tabulation Area (NYC's official neighborhood-level census boundaries).",
  },
];

export default function WelcomeGuide({ open, onClose }) {
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (event) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="welcome-backdrop" onClick={onClose} role="presentation">
      <div
        className="welcome-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="welcome-title"
        onClick={(event) => event.stopPropagation()}
      >
        <button className="welcome-close" type="button" onClick={onClose} aria-label="Close guide">
          ×
        </button>
        <div className="welcome-scroll">
          <p className="eyebrow">Welcome</p>
          <h2 id="welcome-title">
            This tool screens NYC neighborhoods and public sites to pinpoint where stormwater flooding
            hits vulnerable communities hardest—and matches each site with proven green infrastructure
            solutions.
          </h2>

          <section className="welcome-block" aria-label="How to use this map">
            <h3>How to use this map</h3>
            <ol className="welcome-steps">
              {STEPS.map((step) => (
                <li key={step.n}>
                  <span className="welcome-step-n" aria-hidden="true">
                    {step.n}
                  </span>
                  <span>
                    <strong>{step.title}</strong>
                    {step.text}
                  </span>
                </li>
              ))}
            </ol>
          </section>

          <section className="welcome-block" aria-label="Glossary">
            <h3>Plain-English glossary</h3>
            <dl className="welcome-glossary">
              {GLOSSARY.map((item) => (
                <div key={item.term}>
                  <dt>{item.term}</dt>
                  <dd>{item.text}</dd>
                </div>
              ))}
            </dl>
          </section>
        </div>
        <div className="welcome-footer">
          <button className="welcome-start" type="button" onClick={onClose}>
            Start exploring →
          </button>
        </div>
      </div>
    </div>
  );
}
