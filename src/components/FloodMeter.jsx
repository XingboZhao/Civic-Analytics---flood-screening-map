export default function FloodMeter({ impact }) {
  if (!impact) return null;
  const width = Math.max(0, Math.min(100, impact.percent));
  const detail = [impact.meters, impact.scale].filter(Boolean).join(' · ');

  return (
    <div className={`flood-meter flood-meter-${impact.level}`}>
      <div className="flood-meter-top">
        <strong>{impact.headline}</strong>
        <span className={`exposure-badge exposure-${impact.level}`}>{impact.levelLabel}</span>
      </div>
      <div
        className="flood-meter-track"
        role="meter"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(width)}
        aria-label={impact.headline}
      >
        <span style={{ width: `${width}%` }} />
      </div>
      {detail ? <p className="flood-meter-detail">{detail}</p> : null}
    </div>
  );
}
