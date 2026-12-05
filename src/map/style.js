import { COLORS, FLOOD_CATEGORIES, SPACE_TYPES } from '../lib/constants.js';
import { EMPTY_COLLECTION } from '../lib/geo.js';

export const SOURCE_IDS = {
  ntas: 'ntas',
  candidates: 'candidates',
  flood: 'flood',
  parks: 'parks',
  colpAll: 'colpAll',
  colpFinal: 'colpFinal',
  gi: 'gi',
  tracts: 'tracts',
  brownsvilleBoundary: 'brownsvilleBoundary',
  hub: 'hub',
  hubs: 'hubs',
  selection: 'selection',
};

export const INTERACTIVE_LAYERS = [
  'hubs-garden-circle',
  'hubs-garden-fill',
  'hubs-open-circle',
  'hubs-open-fill',
  'hubs-vacant-circle',
  'colp-final-circle',
  'colp-all-circle',
  'gi-circle',
  'parks-fill',
  'hub-boundary-fill',
  // Tracts above the Brownsville envelope / flood fills so ACS choropleth clicks work.
  'tracts-fill',
  'tracts-line',
  'brownsville-boundary-fill',
  'flood-fill-deep',
  'flood-fill-nuisance',
  'candidates-fill',
  'ntas-fill',
];

function geojsonSource() {
  return { type: 'geojson', data: EMPTY_COLLECTION };
}

const hubStrokeColor = [
  'case',
  ['==', ['get', 'outside_hub'], true],
  COLORS.hubOutsideStroke,
  COLORS.hubInsideStroke,
];

export function buildMapStyle() {
  return {
    sources: {
      [SOURCE_IDS.ntas]: geojsonSource(),
      [SOURCE_IDS.candidates]: geojsonSource(),
      [SOURCE_IDS.flood]: geojsonSource(),
      [SOURCE_IDS.parks]: geojsonSource(),
      [SOURCE_IDS.colpAll]: geojsonSource(),
      [SOURCE_IDS.colpFinal]: geojsonSource(),
      [SOURCE_IDS.gi]: geojsonSource(),
      [SOURCE_IDS.tracts]: geojsonSource(),
      [SOURCE_IDS.brownsvilleBoundary]: geojsonSource(),
      [SOURCE_IDS.hub]: geojsonSource(),
      [SOURCE_IDS.hubs]: geojsonSource(),
      [SOURCE_IDS.selection]: geojsonSource(),
    },
    layers: [
      {
        id: 'ntas-fill',
        type: 'fill',
        source: SOURCE_IDS.ntas,
        paint: {
          'fill-color': COLORS.ntaFill,
          'fill-opacity': 0.55,
        },
      },
      {
        id: 'ntas-line',
        type: 'line',
        source: SOURCE_IDS.ntas,
        paint: {
          'line-color': COLORS.ntaLine,
          'line-width': 0.7,
          'line-opacity': 0.8,
        },
      },
      {
        id: 'candidates-fill',
        type: 'fill',
        source: SOURCE_IDS.candidates,
        paint: {
          'fill-color': [
            'case',
            ['==', ['get', 'screening_status'], 'pilot_selected'],
            COLORS.pilotFill,
            COLORS.candidateFill,
          ],
          'fill-opacity': [
            'case',
            ['==', ['get', 'screening_status'], 'pilot_selected'],
            0.42,
            0.34,
          ],
        },
      },
      {
        id: 'candidates-line',
        type: 'line',
        source: SOURCE_IDS.candidates,
        paint: {
          'line-color': [
            'case',
            ['==', ['get', 'screening_status'], 'pilot_selected'],
            COLORS.pilotLine,
            COLORS.candidateLine,
          ],
          'line-width': [
            'case',
            ['==', ['get', 'screening_status'], 'pilot_selected'],
            2.4,
            1.6,
          ],
        },
      },
      {
        id: 'flood-fill-nuisance',
        type: 'fill',
        source: SOURCE_IDS.flood,
        filter: ['==', ['get', 'flooding_category'], FLOOD_CATEGORIES.nuisance],
        layout: { visibility: 'none' },
        paint: {
          'fill-color': COLORS.floodNuisance,
          'fill-opacity': 0.42,
        },
      },
      {
        id: 'flood-fill-deep',
        type: 'fill',
        source: SOURCE_IDS.flood,
        filter: ['==', ['get', 'flooding_category'], FLOOD_CATEGORIES.deep],
        layout: { visibility: 'none' },
        paint: {
          'fill-color': COLORS.floodDeep,
          'fill-opacity': 0.52,
        },
      },
      {
        id: 'flood-line',
        type: 'line',
        source: SOURCE_IDS.flood,
        layout: { visibility: 'none' },
        paint: {
          'line-color': COLORS.floodLine,
          'line-width': 0.8,
          'line-opacity': 0.65,
        },
      },
      {
        id: 'brownsville-boundary-fill',
        type: 'fill',
        source: SOURCE_IDS.brownsvilleBoundary,
        layout: { visibility: 'none' },
        paint: {
          'fill-color': COLORS.brownsvilleBoundary,
          'fill-opacity': 0.05,
        },
      },
      {
        id: 'brownsville-boundary-line',
        type: 'line',
        source: SOURCE_IDS.brownsvilleBoundary,
        layout: { visibility: 'none' },
        paint: {
          'line-color': COLORS.brownsvilleBoundary,
          'line-width': 2.4,
        },
      },
      {
        id: 'tracts-fill',
        type: 'fill',
        source: SOURCE_IDS.tracts,
        layout: { visibility: 'none' },
        paint: {
          'fill-color': 'rgba(148, 163, 184, 0.18)',
          'fill-opacity': 0.72,
          'fill-outline-color': COLORS.tractLine,
        },
      },
      {
        id: 'tracts-line',
        type: 'line',
        source: SOURCE_IDS.tracts,
        layout: { visibility: 'none' },
        paint: {
          'line-color': COLORS.tractLine,
          'line-width': 1.1,
          'line-opacity': 0.9,
        },
      },
      {
        id: 'parks-fill',
        type: 'fill',
        source: SOURCE_IDS.parks,
        layout: { visibility: 'none' },
        paint: {
          'fill-color': COLORS.parksFill,
          'fill-opacity': 0.55,
        },
      },
      {
        id: 'parks-line',
        type: 'line',
        source: SOURCE_IDS.parks,
        layout: { visibility: 'none' },
        paint: {
          'line-color': [
            'case',
            ['==', ['get', 'flood_exposed'], true],
            COLORS.parksExposed,
            COLORS.parksLine,
          ],
          'line-width': [
            'case',
            ['==', ['get', 'flood_exposed'], true],
            2,
            0.9,
          ],
        },
      },
      {
        id: 'hub-boundary-fill',
        type: 'fill',
        source: SOURCE_IDS.hub,
        layout: { visibility: 'none' },
        paint: {
          'fill-color': COLORS.hubFill,
          'fill-opacity': 0.16,
        },
      },
      {
        id: 'hub-boundary-line',
        type: 'line',
        source: SOURCE_IDS.hub,
        layout: { visibility: 'none' },
        paint: {
          'line-color': COLORS.hubLine,
          'line-width': 2.8,
        },
      },
      {
        id: 'colp-all-circle',
        type: 'circle',
        source: SOURCE_IDS.colpAll,
        layout: { visibility: 'none' },
        paint: {
          'circle-radius': 5.5,
          'circle-color': COLORS.colpAll,
          'circle-stroke-color': '#FFFFFF',
          'circle-stroke-width': 1.2,
          'circle-opacity': 0.92,
        },
      },
      {
        id: 'colp-final-circle',
        type: 'circle',
        source: SOURCE_IDS.colpFinal,
        layout: { visibility: 'none' },
        paint: {
          'circle-radius': 8,
          'circle-color': COLORS.colpFinal,
          'circle-stroke-color': '#FFFFFF',
          'circle-stroke-width': 2,
          'circle-opacity': 0.95,
        },
      },
      {
        id: 'gi-circle',
        type: 'circle',
        source: SOURCE_IDS.gi,
        layout: { visibility: 'none' },
        paint: {
          'circle-radius': 2.4,
          'circle-color': COLORS.gi,
          'circle-stroke-color': '#FFFFFF',
          'circle-stroke-width': 0.7,
          'circle-opacity': 0.75,
        },
      },
      {
        id: 'hubs-garden-fill',
        type: 'fill',
        source: SOURCE_IDS.hubs,
        filter: ['==', ['get', 'space_type'], SPACE_TYPES.community_garden],
        layout: { visibility: 'none' },
        paint: {
          'fill-color': COLORS.hubGarden,
          'fill-opacity': 0.55,
        },
      },
      {
        id: 'hubs-garden-line',
        type: 'line',
        source: SOURCE_IDS.hubs,
        filter: ['==', ['get', 'space_type'], SPACE_TYPES.community_garden],
        layout: { visibility: 'none' },
        paint: {
          'line-color': hubStrokeColor,
          'line-width': 2.4,
        },
      },
      {
        id: 'hubs-garden-circle',
        type: 'circle',
        source: SOURCE_IDS.hubs,
        filter: [
          'all',
          ['==', ['get', 'space_type'], SPACE_TYPES.community_garden],
          ['==', ['geometry-type'], 'Point'],
        ],
        layout: { visibility: 'none' },
        paint: {
          'circle-radius': 8,
          'circle-color': COLORS.hubGarden,
          'circle-stroke-color': hubStrokeColor,
          'circle-stroke-width': 2,
        },
      },
      {
        id: 'hubs-open-fill',
        type: 'fill',
        source: SOURCE_IDS.hubs,
        filter: ['==', ['get', 'space_type'], SPACE_TYPES.open_space],
        layout: { visibility: 'none' },
        paint: {
          'fill-color': COLORS.hubOpenSpace,
          'fill-opacity': 0.5,
        },
      },
      {
        id: 'hubs-open-line',
        type: 'line',
        source: SOURCE_IDS.hubs,
        filter: ['==', ['get', 'space_type'], SPACE_TYPES.open_space],
        layout: { visibility: 'none' },
        paint: {
          'line-color': hubStrokeColor,
          'line-width': 2.6,
        },
      },
      {
        id: 'hubs-open-circle',
        type: 'circle',
        source: SOURCE_IDS.hubs,
        filter: [
          'all',
          ['==', ['get', 'space_type'], SPACE_TYPES.open_space],
          ['==', ['geometry-type'], 'Point'],
        ],
        layout: { visibility: 'none' },
        paint: {
          'circle-radius': 8,
          'circle-color': COLORS.hubOpenSpace,
          'circle-stroke-color': hubStrokeColor,
          'circle-stroke-width': 2,
        },
      },
      {
        id: 'hubs-vacant-circle',
        type: 'circle',
        source: SOURCE_IDS.hubs,
        filter: ['==', ['get', 'space_type'], SPACE_TYPES.vacant_lot],
        layout: { visibility: 'none' },
        paint: {
          'circle-radius': 9,
          'circle-color': COLORS.hubVacant,
          'circle-stroke-color': hubStrokeColor,
          'circle-stroke-width': 2.4,
        },
      },
      {
        id: 'selection-fill',
        type: 'fill',
        source: SOURCE_IDS.selection,
        filter: ['any', ['==', ['geometry-type'], 'Polygon'], ['==', ['geometry-type'], 'MultiPolygon']],
        paint: {
          'fill-color': '#111827',
          'fill-opacity': 0.12,
        },
      },
      {
        id: 'selection-line',
        type: 'line',
        source: SOURCE_IDS.selection,
        filter: ['any', ['==', ['geometry-type'], 'Polygon'], ['==', ['geometry-type'], 'MultiPolygon']],
        paint: {
          'line-color': '#111827',
          'line-width': 3,
        },
      },
      {
        id: 'selection-point',
        type: 'circle',
        source: SOURCE_IDS.selection,
        filter: ['==', ['geometry-type'], 'Point'],
        paint: {
          'circle-radius': 11,
          'circle-color': 'rgba(17,24,39,0.12)',
          'circle-stroke-color': '#111827',
          'circle-stroke-width': 2.5,
        },
      },
    ],
  };
}
