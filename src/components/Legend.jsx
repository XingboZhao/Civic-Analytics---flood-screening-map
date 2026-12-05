import { COLORS } from '../lib/constants.js';
import { TRACT_MODES, TRACT_NULL_COLOR, tractLegendStops } from '../lib/tracts.js';

function Item({ color, label, shape = 'box', outlined = false, stroke }) {
  const style =
    shape === 'circle'
      ? {
          background: color,
          borderRadius: '50%',
          border: `2px solid ${stroke || 'white'}`,
          boxShadow: '0 0 0 1px rgba(17,24,39,.25)',
        }
      : {
          background: color,
          border: outlined ? `2px solid ${stroke || COLORS.hubLine}` : '1px solid rgba(17,24,39,.25)',
        };
  return (
    <div className="legend-row">
      <span className={`legend-swatch ${shape}`} style={style} />
      <span>{label}</span>
    </div>
  );
}

export default function Legend({
  stage,
  visibility,
  floodPlaceholder,
  tractMode,
  tractsCollection,
}) {
  if (stage === 'city') {
    return (
      <section className="panel-section legend" aria-label="Legend">
        <h2>Legend</h2>
        {visibility.ntas ? <Item color={COLORS.ntaFill} label="Neighborhood Tabulation Areas" /> : null}
        {visibility.candidates ? (
          <>
            <Item color={COLORS.candidateFill} label="Shortlisted candidate neighborhoods" />
            <Item color={COLORS.pilotFill} label="Brownsville — selected pilot" />
          </>
        ) : null}
      </section>
    );
  }

  const tractStops =
    visibility.tracts && tractMode !== TRACT_MODES.outline
      ? tractLegendStops(tractsCollection, tractMode)
      : [];

  return (
    <section className="panel-section legend" aria-label="Legend">
      <h2>Legend</h2>
      {visibility.flood ? (
        <>
          <Item color={COLORS.floodDeep} label="Deep and contiguous flooding (1 ft and greater)" />
          <Item color={COLORS.floodNuisance} label="Nuisance flooding (4 in to 1 ft)" />
          {floodPlaceholder ? <p className="fine-print">Flood geometry is a placeholder.</p> : null}
        </>
      ) : null}
      {visibility.brownsvilleBoundary ? (
        <Item color="rgba(91,33,182,.12)" stroke={COLORS.brownsvilleBoundary} outlined label="Brownsville pilot boundary" />
      ) : null}
      {visibility.hub ? (
        <Item color="rgba(242,201,76,.35)" stroke={COLORS.hubLine} outlined label="Brownsville South Cloudburst Hub" />
      ) : null}
      {visibility.parks ? (
        <>
          <Item color={COLORS.parksFill} label="NYC Parks Properties" />
          <Item color={COLORS.parksExposed} label="Park intersecting modelled flood area (outline)" />
        </>
      ) : null}
      {visibility.colpAll ? <Item color={COLORS.colpAll} shape="circle" label="All flood-exposed COLP sites (11)" /> : null}
      {visibility.colpFinal ? <Item color={COLORS.colpFinal} shape="circle" label="Separately analyzed COLP sites (3)" /> : null}
      {visibility.hubsGardens ? (
        <Item color={COLORS.hubGarden} stroke={COLORS.hubOutsideStroke} label="Smart Hub — community garden" />
      ) : null}
      {visibility.hubsOpenSpace ? (
        <Item color={COLORS.hubOpenSpace} stroke={COLORS.hubOutsideStroke} label="Smart Hub — open space" />
      ) : null}
      {visibility.hubsVacant ? (
        <Item color={COLORS.hubVacant} shape="circle" stroke={COLORS.hubInsideStroke} label="Smart Hub — vacant lot (inside hub)" />
      ) : null}
      {visibility.gi ? <Item color={COLORS.gi} shape="circle" label="DEP Green Infrastructure" /> : null}
      {visibility.tracts ? (
        tractMode === TRACT_MODES.outline ? (
          <Item color={COLORS.tractOutlineFill} stroke={COLORS.tractLine} outlined label="2020 Census tracts (outlines)" />
        ) : (
          <>
            <p className="legend-subtitle">
              {tractMode === TRACT_MODES.income
                ? 'Median household income (ACS 2020–2024)'
                : 'Total population (ACS 2020–2024)'}
            </p>
            {tractStops.map((stop) => (
              <Item key={stop.label} color={stop.color} label={stop.label} />
            ))}
            <Item color={TRACT_NULL_COLOR} stroke={COLORS.tractLine} outlined label="No data / suppressed" />
          </>
        )
      ) : null}
      <p className="fine-print">Red outline or stroke marks a Smart Hub candidate outside the Cloudburst Hub boundary.</p>
    </section>
  );
}
