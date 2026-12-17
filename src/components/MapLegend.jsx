import { COLORS } from '../lib/constants.js';
import { formatNumber } from '../lib/format.js';

function Swatch({ color, shape = 'box', stroke }) {
  const style =
    shape === 'circle'
      ? {
          background: color,
          borderRadius: '50%',
          border: `2px solid ${stroke || '#fff'}`,
          boxShadow: '0 1px 2px rgba(23, 32, 43, 0.28)',
        }
      : shape === 'line'
        ? {
            background: 'transparent',
            border: `2px solid ${color}`,
          }
        : {
            background: color,
            border: '1px solid rgba(23, 32, 43, 0.18)',
          };
  return <span className={`legend-swatch ${shape}`} style={style} />;
}

function Row({ children }) {
  return <div className="map-legend-row">{children}</div>;
}

export default function MapLegend({ stage, visibility, summary, onToggle, onToggleParksColp }) {
  const giCount = formatNumber(summary?.giTotal || 0);
  const parksOn = Boolean(visibility.parks || visibility.colpAll || visibility.colpFinal);

  if (stage === 'city') {
    return (
      <aside className="map-legend" aria-label="Map legend">
        <h2>Citywide screening</h2>
        {visibility.ntas ? (
          <Row>
            <Swatch color="rgba(197, 206, 214, 0.9)" shape="line" />
            <span>Neighborhood tabulation areas</span>
          </Row>
        ) : null}
        {visibility.candidates ? (
          <>
            <Row>
              <Swatch color={COLORS.candidateFill} />
              <span>Shortlisted neighborhood</span>
            </Row>
            <Row>
              <Swatch color={COLORS.pilotFill} />
              <span>Brownsville, selected pilot</span>
            </Row>
          </>
        ) : null}
      </aside>
    );
  }

  return (
    <aside className="map-legend" aria-label="Map legend">
      <h2>Brownsville pilot</h2>
      {visibility.brownsvilleBoundary ? (
        <Row>
          <Swatch color={COLORS.brownsvilleBoundary} shape="line" />
          <span>Brownsville boundary</span>
        </Row>
      ) : null}
      {visibility.hub ? (
        <Row>
          <Swatch color="rgba(242, 201, 76, 0.55)" stroke={COLORS.hubLine} shape="line" />
          <span>Cloudburst Hub</span>
        </Row>
      ) : null}
      <Row>
        <Swatch color={COLORS.hubInside} shape="circle" />
        <span>Inside Cloudburst Hub</span>
      </Row>
      <Row>
        <Swatch color={COLORS.hubOutside} shape="circle" />
        <span>Outside Cloudburst Hub</span>
      </Row>
      <div className="map-legend-toggles">
        <label>
          <input type="checkbox" checked={Boolean(visibility.gi)} onChange={() => onToggle('gi')} />
          <Swatch color={COLORS.gi} shape="circle" stroke="rgba(255,255,255,0.9)" />
          <span>Green infrastructure ({giCount})</span>
        </label>
        <label>
          <input type="checkbox" checked={Boolean(visibility.flood)} onChange={() => onToggle('flood')} />
          <Swatch color={COLORS.floodDeep} />
          <span>Flood zones</span>
        </label>
        <label>
          <input type="checkbox" checked={parksOn} onChange={onToggleParksColp} />
          <Swatch color={COLORS.parksFill} stroke={COLORS.parksLine} shape="line" />
          <span>Parks / COLP</span>
        </label>
      </div>
    </aside>
  );
}
