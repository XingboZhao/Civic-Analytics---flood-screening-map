import { useState } from 'react';
import {
  aboutContent,
  referenceContent,
  resultsContent,
} from '../data/projectTabsContent.js';
import { describeInventoryFlood } from '../lib/floodCopy.js';
import FloodMeter from './FloodMeter.jsx';

function Section({ heading, paragraphs = [], bullets = [] }) {
  return (
    <section className="story-section">
      <h2>{heading}</h2>
      {paragraphs.map((paragraph) => (
        <p key={paragraph} className="panel-copy">
          {paragraph}
        </p>
      ))}
      {bullets.length ? (
        <ul className="reading-list">
          {bullets.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}

function AboutPanel() {
  const { title, lead, sections, credits } = aboutContent;
  return (
    <div className="info-panel">
      <section className="story-section info-lead">
        <h2>{title}</h2>
        <p>{lead}</p>
      </section>
      {sections.map((section) => (
        <Section key={section.heading} {...section} />
      ))}
      <section className="story-section sources">
        <h2>{credits.heading}</h2>
        <ul>
          {credits.sources.map((source) => (
            <li key={source}>{source}</li>
          ))}
        </ul>
        <p className="fine-print">{credits.teamNote}</p>
      </section>
      <details className="story-section methods-fold">
        <summary>Data and methods</summary>
        {credits.methods.map((paragraph) => (
          <p key={paragraph} className="panel-copy">
            {paragraph}
          </p>
        ))}
      </details>
    </div>
  );
}

function SitePhoto({ site }) {
  const [failed, setFailed] = useState(false);
  if (!site.imageUrl || failed) {
    return <p className="site-photo-fallback">No site photo on the source page</p>;
  }
  return (
    <img
      className="site-photo"
      src={site.imageUrl}
      alt={site.siteName}
      onError={() => setFailed(true)}
    />
  );
}

function ReferencePanel() {
  const { title, lead, columns, sites } = referenceContent;
  return (
    <div className="info-panel">
      <section className="story-section info-lead">
        <h2>{title}</h2>
        <p>{lead}</p>
      </section>
      <div className="benchmark-list">
        {sites.map((site) => (
          <article className="benchmark-card" key={site.id}>
            <SitePhoto site={site} />
            {site.sourceUrl ? (
              <a className="site-source-link" href={site.sourceUrl} target="_blank" rel="noreferrer">
                View source
              </a>
            ) : null}
            <header>
              <h3>{site.siteName}</h3>
              <span className="benchmark-type">
                {site.siteId} · {site.spaceType}
              </span>
            </header>
            <FloodMeter impact={describeInventoryFlood(site)} />
            <dl>
              {columns
                .filter(
                  (column) =>
                    column.key !== 'siteName' &&
                    column.key !== 'spaceType' &&
                    column.key !== 'floodSummary',
                )
                .map((column) => (
                  <div key={column.key}>
                    <dt>{column.label}</dt>
                    <dd>{site[column.key]}</dd>
                  </div>
                ))}
            </dl>
          </article>
        ))}
      </div>
    </div>
  );
}

function ResultsPanel({ onViewCandidates }) {
  const { title, lead, cards, findings, viewMapLabel, viewMapDetail } = resultsContent;
  return (
    <div className="info-panel">
      <section className="story-section info-lead">
        <h2>{title}</h2>
        <p>{lead}</p>
        <div className="stat-grid">
          {cards.map((card) => (
            <div className="stat" key={card.label}>
              <span>{card.label}</span>
              <strong>{card.value}</strong>
              <small>{card.detail}</small>
            </div>
          ))}
        </div>
      </section>
      <section className="story-section">
        <h2>Screening findings</h2>
        <ul className="reading-list">
          {findings.map((finding) => (
            <li key={finding}>{finding}</li>
          ))}
        </ul>
      </section>
      <button className="primary-card" type="button" onClick={onViewCandidates}>
        <span>{viewMapLabel}</span>
        <strong>{viewMapDetail}</strong>
      </button>
    </div>
  );
}

export default function ProjectPanels({ panel, onViewCandidates }) {
  if (panel === 'about') return <AboutPanel />;
  if (panel === 'reference') return <ReferencePanel />;
  if (panel === 'results') return <ResultsPanel onViewCandidates={onViewCandidates} />;
  return null;
}
