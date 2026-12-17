import { escapeHtml, formatNumber } from './format.js';

const SQFT_PER_M2 = 10.76391041671;

function formatMeters(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return null;
  return `${new Intl.NumberFormat('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(number)} m²`;
}

function formatSiteSqft(siteM2) {
  const sqft = Number(siteM2) * SQFT_PER_M2;
  if (!Number.isFinite(sqft) || sqft <= 0) return null;
  const step = sqft >= 1000 ? 50 : 10;
  const rounded = Math.round(sqft / step) * step;
  return `~${formatNumber(rounded)} sq ft`;
}

export function exposureLevel(percent) {
  const number = Number(percent);
  if (!Number.isFinite(number)) return null;
  if (number >= 70) return { id: 'high', label: 'High flood exposure' };
  if (number >= 35) return { id: 'moderate', label: 'Moderate flood exposure' };
  return { id: 'lower', label: 'Lower flood exposure' };
}

/** Plain-language flood overlap for popups and sidebar cards. */
export function describeFlood({ percent, siteM2 = null, floodM2 = null } = {}) {
  const value = Number(percent);
  if (!Number.isFinite(value)) return null;
  const clamped = Math.max(0, Math.min(100, value));
  const rounded = Math.round(clamped);
  const level = exposureLevel(clamped);
  const siteMeters = formatMeters(siteM2);
  const floodMeters = formatMeters(floodM2);
  const scale = formatSiteSqft(siteM2);
  const meters = [siteMeters ? `${siteMeters} site` : null, floodMeters ? `${floodMeters} modelled flood` : null]
    .filter(Boolean)
    .join(' · ');
  return {
    percent: clamped,
    rounded,
    headline:
      rounded >= 100
        ? 'This whole site floods during heavy rain'
        : `~${rounded}% of this site floods during heavy rain`,
    meters,
    scale,
    level: level.id,
    levelLabel: level.label,
  };
}

export function floodMeterHtml(impact) {
  if (!impact) return '';
  const width = Math.max(0, Math.min(100, impact.percent));
  const detail = [impact.meters, impact.scale].filter(Boolean).join(' · ');
  return `<div class="flood-meter flood-meter-${impact.level}"><div class="flood-meter-top"><strong>${escapeHtml(impact.headline)}</strong><span class="exposure-badge exposure-${impact.level}">${escapeHtml(impact.levelLabel)}</span></div><div class="flood-meter-track" role="meter" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(width)}" aria-label="${escapeHtml(impact.headline)}"><span style="width:${width}%"></span></div>${detail ? `<p class="flood-meter-detail">${escapeHtml(detail)}</p>` : ''}</div>`;
}

export function describeInventoryFlood(site) {
  if (!site || site.floodOverlapPct == null) return null;
  return describeFlood({
    percent: site.floodOverlapPct,
    siteM2: site.siteAreaM2,
    floodM2: site.floodAreaM2,
  });
}
