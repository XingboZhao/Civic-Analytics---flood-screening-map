import { formatCurrency, formatNumber } from './format.js';

export const TRACT_MODES = {
  outline: 'outline',
  income: 'income',
  population: 'population',
};

export const TRACT_MODE_OPTIONS = [
  { id: TRACT_MODES.outline, label: 'Tract outlines only' },
  { id: TRACT_MODES.income, label: 'Choropleth · median household income' },
  { id: TRACT_MODES.population, label: 'Choropleth · total population' },
];

export const TRACT_INCOME_COLORS = ['#f7fbcc', '#c7e9b4', '#7fcdbb', '#41b6c4', '#2c7fb8', '#253494'];
export const TRACT_POPULATION_COLORS = ['#fff7bc', '#fee391', '#fec44f', '#fe9929', '#ec7014', '#cc4c02'];
export const TRACT_NULL_COLOR = 'rgba(148, 163, 184, 0.28)';

function numericValues(features, property) {
  return features
    .map((feature) => Number(feature?.properties?.[property]))
    .filter((value) => Number.isFinite(value));
}

function quantileBreaks(values, classes = 5) {
  if (!values.length) return [];
  const ordered = [...values].sort((a, b) => a - b);
  if (ordered.length === 1) return [];
  const breaks = [];
  for (let i = 1; i < classes; i += 1) {
    const position = (i * (ordered.length - 1)) / classes;
    const low = Math.floor(position);
    const high = Math.min(low + 1, ordered.length - 1);
    const frac = position - low;
    const value = Math.round(ordered[low] * (1 - frac) + ordered[high] * frac);
    if (!breaks.length || value > breaks[breaks.length - 1]) breaks.push(value);
  }
  return breaks;
}

export function propertyForTractMode(mode) {
  if (mode === TRACT_MODES.population) return 'total_population';
  if (mode === TRACT_MODES.income) return 'median_household_income';
  return null;
}

export function colorsForTractMode(mode) {
  if (mode === TRACT_MODES.population) return TRACT_POPULATION_COLORS;
  return TRACT_INCOME_COLORS;
}

export function buildTractFillColorExpression(collection, mode) {
  const property = propertyForTractMode(mode);
  if (!property) return TRACT_NULL_COLOR;

  const features = collection?.features || [];
  const metaBreaks = collection?.metadata?.acs?.breaks?.[property];
  const values = numericValues(features, property);
  const breaks =
    Array.isArray(metaBreaks) && metaBreaks.length
      ? metaBreaks.map(Number).filter((value) => Number.isFinite(value))
      : quantileBreaks(values);
  const colors = colorsForTractMode(mode);
  const classCount = Math.min(colors.length, Math.max(breaks.length + 1, 1));
  const ramp = colors.slice(0, classCount);

  if (!values.length) {
    return TRACT_NULL_COLOR;
  }

  // step: [step, input, color0, break1, color1, break2, color2, ...]
  const expression = ['step', ['to-number', ['get', property]], ramp[0]];
  for (let i = 0; i < breaks.length && i + 1 < ramp.length; i += 1) {
    expression.push(breaks[i], ramp[i + 1]);
  }

  return [
    'case',
    ['==', ['typeof', ['get', property]], 'number'],
    expression,
    TRACT_NULL_COLOR,
  ];
}

export function tractLegendStops(collection, mode) {
  const property = propertyForTractMode(mode);
  if (!property) return [];

  const features = collection?.features || [];
  const values = numericValues(features, property);
  if (!values.length) return [];

  const metaBreaks = collection?.metadata?.acs?.breaks?.[property];
  const breaks =
    Array.isArray(metaBreaks) && metaBreaks.length
      ? metaBreaks.map(Number).filter((value) => Number.isFinite(value))
      : quantileBreaks(values);
  const colors = colorsForTractMode(mode);
  const edges = [Math.min(...values), ...breaks, Math.max(...values)];
  const stops = [];

  for (let i = 0; i < edges.length - 1; i += 1) {
    const from = edges[i];
    const to = edges[i + 1];
    if (!Number.isFinite(from) || !Number.isFinite(to)) continue;
    stops.push({
      color: colors[Math.min(i, colors.length - 1)],
      label:
        mode === TRACT_MODES.income
          ? `${formatCurrency(from)} – ${formatCurrency(to)}`
          : `${formatNumber(from)} – ${formatNumber(to)}`,
    });
  }
  return stops;
}

export function summarizeTractAcs(collection) {
  const features = collection?.features || [];
  const metaSummary = collection?.metadata?.acs?.summary || {};
  const populations = numericValues(features, 'total_population');
  const incomes = numericValues(features, 'median_household_income');

  const totalPopulation =
    metaSummary.total_population ??
    (populations.length ? populations.reduce((sum, value) => sum + value, 0) : null);
  const meanTractPopulation =
    metaSummary.mean_tract_population ??
    (populations.length ? Math.round(totalPopulation / populations.length) : null);
  const meanMedianIncome =
    metaSummary.mean_median_household_income ??
    (incomes.length
      ? Math.round(incomes.reduce((sum, value) => sum + value, 0) / incomes.length)
      : null);
  const medianOfMedians = metaSummary.median_of_tract_median_household_income ?? null;

  return {
    tractTotal: features.length,
    totalPopulation,
    meanTractPopulation,
    meanMedianIncome,
    medianOfMedians,
    tractsWithIncome: incomes.length,
    tractsWithPopulation: populations.length,
    citation:
      collection?.metadata?.acs?.citation ||
      'U.S. Census Bureau, 2020–2024 ACS 5-Year Estimates',
    hasAcs: populations.length > 0 || incomes.length > 0,
  };
}
