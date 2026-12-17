import {
  EMPTY_COLLECTION,
  countFeatures,
  featuresOf,
  hubMarkerCollection,
  spotlightMask,
  tagPointsInsideBoundary,
} from './geo.js';
import { formatNumber } from './format.js';
import { publicUrl } from './publicUrl.js';
import { summarizeTractAcs } from './tracts.js';

export const DATA_SOURCES = [
  { id: 'ntas', label: 'NYC Neighborhood Tabulation Areas', path: publicUrl('data/ntas.geojson') },
  {
    id: 'candidates',
    label: 'Shortlisted candidate neighborhoods',
    path: publicUrl('data/custom/candidate_neighborhoods.geojson'),
  },
  {
    id: 'flood',
    label: 'Modelled stormwater flood areas',
    path: publicUrl('data/brownsville_flood_zones.geojson'),
  },
  { id: 'parks', label: 'NYC Parks Properties', path: publicUrl('data/brownsville_parks.geojson') },
  {
    id: 'colpAll',
    label: 'All flood-exposed COLP sites (11)',
    path: publicUrl('data/custom/colp_all_flood_exposed.geojson'),
  },
  {
    id: 'colpFinal',
    label: 'Separately analyzed COLP sites (3)',
    path: publicUrl('data/custom/colp_final_separate.geojson'),
  },
  {
    id: 'gi',
    label: 'DEP Green Infrastructure',
    path: publicUrl('data/brownsville_green_infrastructure.geojson'),
  },
  {
    id: 'tracts',
    label: '2020 Census tracts',
    path: publicUrl('data/brownsville_census_tracts.geojson'),
  },
  {
    id: 'brownsvilleBoundary',
    label: 'Brownsville pilot boundary',
    path: publicUrl('data/custom/brownsville_boundary.geojson'),
  },
  {
    id: 'hub',
    label: 'Brownsville South Cloudburst Hub',
    path: publicUrl('data/custom/cloudburst_hub_boundary.geojson'),
  },
  {
    id: 'hubs',
    label: 'Smart Hub candidate sites',
    path: publicUrl('data/custom/smart_hub_candidates.geojson'),
  },
];

async function fetchCollection(source) {
  const response = await fetch(source.path);
  if (!response.ok) {
    throw new Error(`${source.label} failed to load (${response.status})`);
  }
  const payload = await response.json();
  if (payload?.type !== 'FeatureCollection' || !Array.isArray(payload.features)) {
    throw new Error(`${source.label} is not a FeatureCollection`);
  }
  return payload;
}

export async function loadAllLayers() {
  const entries = await Promise.all(
    DATA_SOURCES.map(async (source) => {
      try {
        const collection = await fetchCollection(source);
        return [source.id, { collection, error: null }];
      } catch (error) {
        return [source.id, { collection: EMPTY_COLLECTION, error: error.message }];
      }
    }),
  );
  const layers = Object.fromEntries(entries);
  const data = Object.fromEntries(
    Object.entries(layers).map(([id, value]) => [id, value.collection]),
  );
  data.gi = tagPointsInsideBoundary(data.gi, data.brownsvilleBoundary);
  data.hubMarkers = hubMarkerCollection(data.hubs);
  data.cityMask = spotlightMask(data.brownsvilleBoundary);
  const errors = Object.entries(layers)
    .filter(([, value]) => value.error)
    .map(([id, value]) => ({ id, message: value.error }));
  return { data, errors };
}

function countWhere(collection, predicate) {
  return featuresOf(collection).filter(predicate).length;
}

export function summarizeData(data) {
  const candidates = featuresOf(data?.candidates);
  const hubs = featuresOf(data?.hubs);
  const colpAll = featuresOf(data?.colpAll);
  const colpFinal = featuresOf(data?.colpFinal);
  const floodCollection = data?.flood;
  const floodPlaceholder = Boolean(
    floodCollection?.metadata?.placeholder ||
      featuresOf(floodCollection).some((feature) => feature.properties?.placeholder),
  );

  const hubsByType = {
    community_garden: hubs.filter((f) => f.properties?.space_type === 'community_garden').length,
    open_space: hubs.filter((f) => f.properties?.space_type === 'open_space').length,
    vacant_lot: hubs.filter((f) => f.properties?.space_type === 'vacant_lot').length,
  };

  return {
    candidateCount: candidates.length || 5,
    candidates,
    brownsville:
      candidates.find((feature) => feature.properties?.nta2020 === 'BK1602') || null,
    parksTotal: countFeatures(data?.parks),
    parksExposed: countWhere(
      data?.parks,
      (feature) => feature.properties?.flood_exposed === true,
    ),
    colpAllTotal: colpAll.length,
    colpFinalTotal: colpFinal.length,
    colpGardenRecords: countWhere(
      data?.colpAll,
      (feature) => feature.properties?.space_type === 'community_garden',
    ),
    hubsTotal: hubs.length,
    hubsByType,
    hubsOutside: hubs.filter((feature) => feature.properties?.outside_hub === true).length,
    hubsInside: hubs.filter((feature) => feature.properties?.outside_hub === false).length,
    giTotal: countFeatures(data?.gi),
    tractTotal: countFeatures(data?.tracts),
    acs: summarizeTractAcs(data?.tracts),
    floodFeatureCount: countFeatures(data?.flood),
    floodPlaceholder,
    hubIsOfficial: data?.hub?.metadata?.is_approximate === false,
  };
}

export function countLabel(count, singular, plural = `${singular}s`) {
  return `${formatNumber(count)} ${count === 1 ? singular : plural}`;
}
