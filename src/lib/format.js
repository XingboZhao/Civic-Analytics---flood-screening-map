export function isPresent(value) {
  return value !== null && value !== undefined && String(value).trim() !== '';
}

export function cleanText(value, fallback = 'Not listed') {
  if (!isPresent(value)) return fallback;
  return String(value).trim();
}

export function titleCase(value) {
  const text = cleanText(value, '');
  if (!text) return '';
  return text
    .toLowerCase()
    .split(/(\s+|[-/])/)
    .map((part) => (/^[a-z]/.test(part) ? part[0].toUpperCase() + part.slice(1) : part))
    .join('');
}

export function formatNumber(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return '—';
  return new Intl.NumberFormat('en-US').format(number);
}

export function formatCurrency(value, { fallback = 'N/A' } = {}) {
  const number = Number(value);
  if (!Number.isFinite(number)) return fallback;
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0,
  }).format(number);
}

export function formatResidents(value, { fallback = 'N/A' } = {}) {
  const number = Number(value);
  if (!Number.isFinite(number)) return fallback;
  return `${formatNumber(number)} residents`;
}

export function formatAcres(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return 'Not listed';
  return `${number < 10 ? number.toFixed(2).replace(/0$/, '') : number.toFixed(1)} ac`;
}

export function formatShare(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return '—';
  return `${Math.round(number * 100)}%`;
}

export function formatBoolean(value) {
  if (value === true) return 'Yes';
  if (value === false) return 'No';
  return 'Unknown';
}

export function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;');
}
