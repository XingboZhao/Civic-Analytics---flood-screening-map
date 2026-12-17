import { useLayoutEffect, useRef } from 'react';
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
  onOpenGuide,
  onResetView,
  summary,
  errors,
  loading,
  selection,
  children,
}) {
  const isPilot = stage === 'pilot';
  const isMap = panel === 'map';
  const bodyRef = useRef(null);

  useLayoutEffect(() => {
    if (bodyRef.current) bodyRef.current.scrollTop = 0;
  }, [panel, stage, sidebarTab, recommendedSiteId]);

  return (
    <aside className={`drawer ${collapsed ? 'drawer-collapsed' : ''}`} aria-label="Project story and controls">
      <div className="drawer-header">
        <div>
          <p className="eyebrow">NYC urban stormwater flooding</p>
          <h1>Brownsville Stormwater Screening and Recommendations</h1>
          <p className="subtitle">Screen neighborhoods, then open a site.</p>
          <div className="header-tools">
            <button className="tool-button" type="button" onClick={onOpenGuide}>
              ? Guide
            </button>
            <button className="tool-button" type="button" onClick={onResetView}>
              Reset view
            </button>
          </div>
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
              3 · Site details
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
                <h2>Citywide screening</h2>
                <p>
                  Five neighborhoods are shortlisted for flood-exposed public land. Brownsville is
                  the pilot. The other four are on Staten Island.
                </p>
                <div className="stat-grid">
                  <Stat label="Shortlisted neighborhoods" value={summary.candidateCount} detail="most exposed public land" />
                  <Stat label="Selected pilot" value="Brownsville" detail="Brooklyn" />
                  <Stat label="Neighborhoods on the map" value="262" detail="official NYC boundaries" />
                  <Stat label="Sites in the pilot" value={formatNumber(summary.hubsTotal)} detail="open Brownsville to compare them" />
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
                            {properties.parks_count} parks · {properties.colp_count} city-owned lots
                          </small>
                        </div>
                      </div>
                    );
                  })}
                </div>
                <p className="fine-print">
                  Click a neighborhood for its card, or open the pilot to see the seven sites.
                </p>
              </section>

              <button className="primary-card" type="button" onClick={onExplorePilot}>
                <span>Open the Brownsville pilot</span>
                <strong>See the 7 sites, flood areas, and green infrastructure →</strong>
              </button>
            </>
          ) : (
            <>
              <section className="story-section">
                <h2>Brownsville pilot</h2>
                <p>
                  Heavy rain on public land: flood areas, parks, and 7 candidate sites. Amber circles
                  are inside the Cloudburst Hub. Crimson circles are outside it.
                </p>
                <div className="stat-grid">
                  <Stat
                    label="City lots in flood areas"
                    value={formatNumber(summary.colpAllTotal)}
                    detail="public land the city can use"
                  />
                  <Stat
                    label="Candidate sites"
                    value={formatNumber(summary.hubsTotal)}
                    detail={`${formatNumber(summary.hubsInside)} inside the hub · ${formatNumber(summary.hubsOutside)} outside`}
                  />
                  <Stat
                    label="Green infrastructure"
                    value={formatNumber(summary.giTotal)}
                    detail="projects already in the ground"
                  />
                  <Stat
                    label="Typical household income"
                    value={summary.acs?.hasAcs ? formatCurrency(summary.acs.meanMedianIncome) : '—'}
                    detail={
                      summary.acs?.hasAcs
                        ? formatResidents(summary.acs.totalPopulation)
                        : 'Census estimate'
                    }
                  />
                </div>
                {summary.floodPlaceholder ? (
                  <p className="notice">Flood areas on this map are a stand-in until the official layer is clipped.</p>
                ) : null}
              </section>

              <section className="story-section">
                <h2>Reading the pilot layers</h2>
                <ul className="reading-list">
                  <li>
                    <strong style={{ color: COLORS.floodDeep }}>Deep blue</strong> is deeper flooding.
                    Lighter blue is shallower street flooding.
                  </li>
                  <li>
                    <strong style={{ color: COLORS.hubInside }}>Amber</strong> markers sit inside the
                    Cloudburst Hub. <strong style={{ color: COLORS.hubOutside }}>Crimson</strong>{' '}
                    markers sit outside it.
                  </li>
                  <li>The gold outline is the Cloudburst Hub: streets and parks being designed to hold extreme rain.</li>
                </ul>
              </section>

              <button className="secondary-card" type="button" onClick={onBackToCity}>
                ← Back to the five neighborhoods
              </button>
            </>
          )}

          {sidebarTab === 'sites' ? null : children}

          {selection && sidebarTab !== 'sites' ? <div className="drawer-selection-anchor" /> : null}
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
