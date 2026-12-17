import { useEffect, useRef } from 'react';
import { PANEL_TABS } from '../data/projectTabsContent.js';
import { COLORS } from '../lib/constants.js';
import { formatCurrency, formatNumber, formatResidents } from '../lib/format.js';
import ProjectPanels from './ProjectPanels.jsx';
import SiteDetails from './SiteDetails.jsx';

function Stat({ label, value, detail }) {
  return (
    <div className="stat">
      <span>{label}</span>
      <strong>{value}</strong>
      {detail ? <small>{detail}</small> : null}
    </div>
  );
}

export default function StoryDrawer({
  panel,
  onPanelChange,
  onViewCandidates,
  stage,
  sidebarTab = 'city',
  recommendedSiteId = 'G1',
  onRecommendedSiteChange,
  onOpenSites,
  collapsed,
  onToggleCollapsed,
  onExplorePilot,
  onBackToCity,
  summary,
  errors,
  loading,
  selection,
  children,
}) {
  const isPilot = stage === 'pilot';
  const isMap = panel === 'map';
  const bodyRef = useRef(null);

  useEffect(() => {
    if (bodyRef.current) bodyRef.current.scrollTop = 0;
  }, [panel, stage, sidebarTab, recommendedSiteId]);

  return (
    <aside className={`drawer ${collapsed ? 'drawer-collapsed' : ''}`} aria-label="Project story and controls">
      <div className="drawer-header">
        <div>
          <p className="eyebrow">NYC urban stormwater flooding</p>
          <h1>Brownsville Stormwater Screening and Recommendations</h1>
          <p className="subtitle">Two-stage screening and Brownsville pilot map</p>
        </div>
        <button className="icon-button" type="button" onClick={onToggleCollapsed} aria-label={collapsed ? 'Expand panel' : 'Collapse panel'}>
          {collapsed ? '›' : '‹'}
        </button>
      </div>

      {!collapsed ? (
        <div className="drawer-body" ref={bodyRef}>
          <div className="panel-tabs" role="tablist" aria-label="Project sections">
            {PANEL_TABS.map((tab) => (
              <button
                key={tab.id}
                type="button"
                role="tab"
                id={`panel-tab-${tab.id}`}
                aria-selected={panel === tab.id}
                aria-controls={`panel-panel-${tab.id}`}
                className={panel === tab.id ? 'active' : ''}
                onClick={() => onPanelChange(tab.id)}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {isMap ? (
          <div id="panel-panel-map" role="tabpanel" aria-labelledby="panel-tab-map">
          <div className="stage-tabs" role="tablist" aria-label="Map stage">
            <button type="button" className={sidebarTab === 'city' ? 'active' : ''} onClick={onBackToCity}>
              1 · Citywide
            </button>
            <button type="button" className={sidebarTab === 'pilot' ? 'active' : ''} onClick={onExplorePilot}>
              2 · Brownsville pilot
            </button>
            <button type="button" className={sidebarTab === 'sites' ? 'active' : ''} onClick={onOpenSites}>
              3 · Site details & recommendations
            </button>
          </div>

          {loading ? <p className="notice">Loading map layers…</p> : null}
          {errors?.length ? (
            <div className="notice notice-error" role="alert">
              <strong>Some layers did not load.</strong>
              <ul>
                {errors.map((error) => (
                  <li key={error.id}>{error.message}</li>
                ))}
              </ul>
            </div>
          ) : null}

          {sidebarTab === 'sites' ? (
            <SiteDetails siteId={recommendedSiteId} onSiteChange={onRecommendedSiteChange} />
          ) : !isPilot ? (
            <>
              <section className="story-section">
                <h2>Citywide GIS screening</h2>
                <p>
                  The citywide view keeps Brownsville as the selected pilot and shortlists four
                  Staten Island neighborhoods: Annadale–Huguenot–Prince&apos;s Bay–Woodrow, New
                  Dorp–Midland Beach, Great Kills–Eltingville, and Todt Hill–Emerson Hill–Lighthouse
                  Hill–Manor Heights. Counts are Parks properties and city-owned COLP parcels.
                </p>
                <div className="stat-grid">
                  <Stat label="Shortlisted areas" value={summary.candidateCount} detail="matched to 2020 NTAs" />
                  <Stat label="Pilot" value="Brownsville" detail="Brooklyn · BK1602" />
                  <Stat label="Citywide NTAs" value="262" detail="DCP 2020 boundaries" />
                  <Stat label="Pilot approach" value="Zoom to site" detail="parks, COLP, GI, flood" />
                </div>
              </section>

              <section className="story-section">
                <h2>Shortlist</h2>
                <div className="candidate-list">
                  {summary.candidates.map((feature) => {
                    const properties = feature.properties || {};
                    const pilot = properties.screening_status === 'pilot_selected';
                    return (
                      <div className="candidate-row" key={properties.nta2020 || properties.ntaname}>
                        <span
                          className="swatch"
                          style={{ background: pilot ? COLORS.pilotFill : COLORS.candidateFill }}
                        />
                        <div>
                          <strong>{properties.ntaname}</strong>
                          <small>
                            {properties.borough} · {properties.nta2020}
                            {pilot ? ' · selected pilot' : ' · shortlisted'}
                          </small>
                          <small>
                            {properties.parks_count} Parks · {properties.colp_count} COLP
                          </small>
                        </div>
                      </div>
                    );
                  })}
                </div>
                <p className="fine-print">
                  Click Brownsville on the map or use the pilot card below to fly to the neighborhood
                  scale. Click any other shortlisted area to read its screening card.
                </p>
              </section>

              <button className="primary-card" type="button" onClick={onExplorePilot}>
                <span>Explore Brownsville Pilot</span>
                <strong>Fly to official boundaries, flood areas, COLP, and 7 Smart Hub candidates →</strong>
              </button>
            </>
          ) : (
            <>
              <section className="story-section">
                <h2>Brownsville pilot</h2>
                <p>
                  The pilot view uses the team&apos;s official ArcGIS boundaries and site layers:
                  Brownsville, the NYC DEP Brownsville South Cloudburst Hub, 11 flood-exposed COLP
                  records, and 7 final non-overlapping Smart Hub candidates.
                </p>
                <div className="stat-grid">
                  <Stat
                    label="Flood-exposed COLP"
                    value={formatNumber(summary.colpAllTotal)}
                    detail={`${formatNumber(summary.colpGardenRecords)} garden parcels · ${formatNumber(summary.colpFinalTotal)} separate`}
                  />
                  <Stat
                    label="Final hub sites"
                    value={formatNumber(summary.hubsTotal)}
                    detail={`${formatNumber(summary.hubsInside)} inside hub · ${formatNumber(summary.hubsOutside)} outside`}
                  />
                  <Stat
                    label="Green infrastructure"
                    value={formatNumber(summary.giTotal)}
                    detail="DEP assets in the pilot envelope"
                  />
                  <Stat
                    label="Median household income"
                    value={summary.acs?.hasAcs ? formatCurrency(summary.acs.meanMedianIncome) : '—'}
                    detail={
                      summary.acs?.hasAcs
                        ? `${formatResidents(summary.acs.totalPopulation)} · mean of tract medians`
                        : 'ACS 2020–2024'
                    }
                  />
                </div>
                <p className="fine-print">
                  Accounting: 11 COLP flood-exposed parcel records include 8 that overlap the 4
                  community gardens. Those garden parcels are not counted again. The remaining 3 COLP
                  sites (1 open space + 2 vacant lots) are analyzed separately and, together with the
                  4 gardens, make the 7 final Smart Hub candidates.
                </p>
                {summary.acs?.hasAcs ? (
                  <p className="fine-print">
                    Demographics: {formatResidents(summary.acs.totalPopulation)} across the Brownsville
                    pilot tracts, with mean tract median household income{' '}
                    {formatCurrency(summary.acs.meanMedianIncome)}. Source:{' '}
                    {summary.acs.citation}.
                  </p>
                ) : null}
                {summary.floodPlaceholder ? (
                  <p className="notice">
                    The flood layer is currently a placeholder. Replace
                    <code> public/data/brownsville_flood_zones.geojson </code>
                    with the clipped official layer from dataset 9i7c-xyvv when it is ready.
                  </p>
                ) : null}
              </section>

              <section className="story-section">
                <h2>Reading the pilot layers</h2>
                <ul className="reading-list">
                  <li>
                    <strong style={{ color: COLORS.floodDeep }}>Deep blue</strong> marks modelled deep
                    flooding; lighter blue marks nuisance flooding.
                  </li>
                  <li>
                    <strong style={{ color: COLORS.hubInside }}>Amber</strong> markers sit inside the
                    Cloudburst Hub. <strong style={{ color: COLORS.hubOutside }}>Crimson</strong>{' '}
                    markers sit outside it.
                  </li>
                  <li>
                    The gold outline is the official traced Brownsville South Cloudburst Hub boundary.
                  </li>
                </ul>
              </section>

              <button className="secondary-card" type="button" onClick={onBackToCity}>
                ← Back to citywide screening
              </button>
            </>
          )}

          {sidebarTab === 'sites' ? null : children}

          {selection && sidebarTab !== 'sites' ? <div className="drawer-selection-anchor" /> : null}

          {sidebarTab === 'sites' ? null : (
          <section className="story-section sources">
            <h2>Data and methods</h2>
            <p>
              Official Brownsville, Cloudburst Hub, COLP, and Smart Hub layers come from
              <code> GIS_layers/</code> via <code>scripts/convert_shapefiles.py</code> (WGS84 GeoJSON in
              <code> public/data/custom/</code>). Supporting Open Data layers still come from
              <code> scripts/fetch_data.py</code>.
            </p>
            <ul>
              <li>Official Brownsville and South Cloudburst Hub boundaries</li>
              <li>11 flood-exposed COLP records and 3 separately analyzed COLP sites</li>
              <li>7 final Smart Hub candidates by space type</li>
              <li>NYC Parks, DEP Green Infrastructure, and Stormwater Flood Maps</li>
              <li>U.S. Census Bureau, 2020–2024 ACS 5-Year Estimates (population &amp; income)</li>
            </ul>
          </section>
          )}
          </div>
          ) : (
            <div id={`panel-panel-${panel}`} role="tabpanel" aria-labelledby={`panel-tab-${panel}`}>
              <ProjectPanels panel={panel} onViewCandidates={onViewCandidates} />
            </div>
          )}
        </div>
      ) : null}
    </aside>
  );
}
