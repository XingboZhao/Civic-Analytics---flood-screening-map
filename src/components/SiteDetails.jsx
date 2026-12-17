import { useEffect, useLayoutEffect, useState } from 'react';
import { formatNumber } from '../lib/format.js';
import { publicUrl } from '../lib/publicUrl.js';

const SITE_ORDER = ['G1', 'G2', 'G3', 'G4', 'P1', 'R1', 'R2'];

function formatScore(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return '—';
  return Number.isInteger(number) ? String(number) : number.toFixed(1);
}

function formatPercent(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return '—';
  return `${number.toFixed(1)}%`;
}

function SitePhoto({ site }) {
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
  }, [site.site_id, site.image]);

  if (!site.image || failed) {
    return (
      <div className="site-photo-fallback" role="img" aria-label={`No photograph available for ${site.site_name}`}>
        <strong>{site.site_id}</strong>
        <span>Site photo unavailable</span>
      </div>
    );
  }

  return (
    <figure className="site-photo">
      <img
        src={publicUrl(site.image)}
        alt={`${site.site_name}, ${site.site_id}`}
        onError={() => setFailed(true)}
      />
      {site.image_note ? <figcaption>{site.image_note}</figcaption> : null}
    </figure>
  );
}

function RankFacts({ rank }) {
  return (
    <>
      <p className="rank-kicker">
        {rank.reference_project}
        {rank.case_id ? ` · ${rank.case_id}` : ''}
      </p>
      <h3>{rank.recommended_intervention}</h3>
      <dl className="rank-facts">
        <div>
          <dt>Estimated local cost</dt>
          <dd>{rank.estimated_local_cost || '—'}</dd>
        </div>
        <div>
          <dt>Evidence</dt>
          <dd>{rank.evidence_level || '—'}</dd>
        </div>
        <div>
          <dt>Who benefits</dt>
          <dd>{rank.who_benefits || '—'}</dd>
        </div>
      </dl>
      <p className="rank-why">{rank.why_it_fits}</p>
      {rank.community_impact ? (
        <p className="rank-impact">
          <strong>Community impact. </strong>
          {rank.community_impact}
        </p>
      ) : null}
    </>
  );
}

export default function SiteDetails({ siteId, onSiteChange }) {
  const [payload, setPayload] = useState(null);
  const [error, setError] = useState('');

  useLayoutEffect(() => {
    const scroller = document.querySelector('.drawer-body');
    if (scroller) scroller.scrollTop = 0;
  }, [siteId]);

  useEffect(() => {
    let active = true;
    fetch(publicUrl('data/site_recommendations.json'))
      .then((response) => {
        if (!response.ok) throw new Error(`Site recommendations failed (${response.status})`);
        return response.json();
      })
      .then((json) => {
        if (active) setPayload(json);
      })
      .catch((loadError) => {
        if (active) setError(loadError.message || 'Site recommendations could not be loaded.');
      });
    return () => {
      active = false;
    };
  }, []);

  const sites = payload?.sites || {};
  const activeId = sites[siteId] ? siteId : 'G1';
  const site = sites[activeId];
  const ranks = site?.ranks || [];
  const featured = ranks.find((rank) => rank.shortlist_rank === 1) || ranks[0];
  const alternates = ranks.filter((rank) => rank.shortlist_rank !== 1);

  return (
    <section className="story-section site-details" aria-label="Site details and recommendations">
      <h2 className="site-panel-title">Site details & recommendations</h2>
      <div className="site-picker">
        <label htmlFor="site-recommendation-select">Site</label>
        <select
          id="site-recommendation-select"
          value={activeId}
          onChange={(event) => onSiteChange(event.target.value)}
        >
          {SITE_ORDER.map((id) => (
            <option key={id} value={id}>
              {id} · {sites[id]?.site_name || id}
            </option>
          ))}
        </select>
      </div>

      {error ? <p className="notice notice-error">{error}</p> : null}
      {!site && !error ? <p className="notice">Loading site recommendations…</p> : null}

      {site && featured ? (
        <>
          <header className="site-heading">
            <span>{site.site_id}</span>
            <h2>{site.site_name}</h2>
          </header>
          <SitePhoto site={site} />

          <div className="stat-grid site-kpis">
            <div className="stat">
              <span>Nearby population</span>
              <strong>{formatNumber(site.nearby_population)}</strong>
              <small>within 400 m</small>
            </div>
            <div className="stat">
              <span>Population density</span>
              <strong>{formatNumber(site.population_density)}</strong>
              <small>people / km²</small>
            </div>
            <div className="stat">
              <span>Poverty rate</span>
              <strong>{formatPercent(site.poverty_rate)}</strong>
              <small>nearby estimate</small>
            </div>
            <div className="stat">
              <span>Priority score</span>
              <strong>{formatScore(featured.priority_score_10)}</strong>
              <small>{featured.eligibility_status || 'Eligibility not listed'}</small>
            </div>
          </div>

          <article className="rank-card rank-card-featured">
            <p className="rank-label">Rank 1 recommendation</p>
            <RankFacts rank={featured} />
          </article>

          {alternates.map((rank) => (
            <details className="rank-card rank-card-alt" key={`${site.site_id}-${rank.shortlist_rank}`}>
              <summary>
                Rank {rank.shortlist_rank} · {rank.recommended_intervention}
              </summary>
              <RankFacts rank={rank} />
            </details>
          ))}

          <p className="fine-print">
            Ranked options are Shortlist ranks 1–3 from THE LIST. Costs on that sheet are still pending
            a financial assessment. Click another amber or crimson site circle to load that site.
          </p>
        </>
      ) : null}
    </section>
  );
}
