export const BASEMAP_STYLE_URL =
  'https://basemaps.cartocdn.com/gl/positron-gl-style/style.json';
export const BASEMAP_URL = BASEMAP_STYLE_URL;
export const BASEMAP_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>';

export const NYC_CENTER = [-73.94, 40.705];
export const NYC_ZOOM = 10.15;
export const BROWNSVILLE_CENTER = [-73.9115, 40.6638];
export const BROWNSVILLE_ZOOM = 13.85;
export const BROWNSVILLE_BOUNDS = [
  [-73.9244, 40.6521],
  [-73.8988, 40.6755],
];

export const STAGES = {
  city: 'city',
  pilot: 'pilot',
};

export const SPACE_TYPES = {
  community_garden: 'community_garden',
  open_space: 'open_space',
  vacant_lot: 'vacant_lot',
};

export const COLORS = {
  candidateFill: '#E8B33C',
  candidateLine: '#8A6100',
  pilotFill: '#7C3AED',
  pilotLine: '#5B21B6',
  ntaFill: '#E9EEF3',
  ntaLine: '#9AA8B5',
  floodNuisance: '#56B4E7',
  floodDeep: '#0B4F8C',
  floodLine: '#083D6E',
  parksFill: '#BFE3C6',
  parksLine: '#237A3B',
  parksExposed: '#E4572E',
  colpAll: '#C45C26',
  colpFinal: '#7A1F1F',
  gi: '#3B82A6',
  hubFill: '#F2C94C',
  hubLine: '#8A6100',
  brownsvilleBoundary: '#4F46E5',
  hubGarden: '#2F6B3B',
  hubOpenSpace: '#1D4E89',
  hubVacant: '#A35C00',
  hubOutsideStroke: '#B91C1C',
  hubInsideStroke: '#FFFFFF',
  hubInside: '#D97706',
  hubOutside: '#B91C1C',
  tractLine: '#4B5563',
  tractOutlineFill: 'rgba(148, 163, 184, 0.12)',
};

export const TRACT_MODE_DEFAULT = 'income';

export const FLOOD_CATEGORIES = {
  nuisance: 'Nuisance flooding (4 in to 1 ft)',
  deep: 'Deep and contiguous flooding (1 ft and greater)',
};

export const LAYER_GROUPS = [
  {
    id: 'city',
    title: 'Citywide screening',
    stage: 'city',
    layers: [
      { id: 'ntas', label: 'Neighborhood Tabulation Areas (NTAs)', source: 'ntas' },
      { id: 'candidates', label: 'Shortlisted candidate neighborhoods', source: 'candidates' },
    ],
  },
  {
    id: 'pilot',
    title: 'Brownsville pilot',
    stage: 'pilot',
    layers: [
      { id: 'flood', label: 'Modelled stormwater flood areas', source: 'flood' },
      { id: 'brownsvilleBoundary', label: 'Brownsville pilot boundary', source: 'brownsvilleBoundary' },
      { id: 'hub', label: 'Brownsville South Cloudburst Hub', source: 'hub' },
      { id: 'parks', label: 'NYC Parks Properties', source: 'parks' },
      { id: 'colpAll', label: 'All flood-exposed COLP sites (11)', source: 'colpAll' },
      { id: 'colpFinal', label: 'Separately analyzed COLP sites (3)', source: 'colpFinal' },
      { id: 'hubsGardens', label: 'Smart Hub candidates — community gardens (4)', source: 'hubs' },
      { id: 'hubsOpenSpace', label: 'Smart Hub candidates — open space (1)', source: 'hubs' },
      { id: 'hubsVacant', label: 'Smart Hub candidates — vacant lots (2)', source: 'hubs' },
      { id: 'gi', label: 'DEP Green Infrastructure', source: 'gi' },
      { id: 'tracts', label: 'Census tracts (ACS 2020–2024)', source: 'tracts' },
    ],
  },
];

export const DEFAULT_VISIBILITY = {
  ntas: true,
  candidates: true,
  flood: true,
  brownsvilleBoundary: true,
  parks: true,
  colpAll: true,
  colpFinal: true,
  gi: true,
  hub: true,
  hubsGardens: true,
  hubsOpenSpace: true,
  hubsVacant: true,
  tracts: false,
};
