/**
 * Editable copy for the story drawer tabs.
 * Update wording here; map logic does not need to change.
 */
import { publicUrl } from '../lib/publicUrl.js';

export const PANEL_TABS = [
  { id: 'map', label: 'Map' },
  { id: 'about', label: 'About our project' },
  { id: 'reference', label: 'Reference sites' },
  { id: 'results', label: 'Results' },
];

export const aboutContent = {
  title: 'About our project',
  lead:
    'New York City’s stormwater system is under pressure from intense cloudburst rain. This prototype screens the city for places where a Smart Stormwater Hub—shared storage, monitoring, and community-scale green infrastructure—can reduce street flooding and keep rain on public land.',
  sections: [
    {
      heading: 'Brownsville Stormwater Screening & Recommendations',
      paragraphs: [
        'A Smart Stormwater Hub pairs an existing public site (a garden, park, or vacant lot) with rainwater harvesting, storage, and simple monitoring. The goal is distributed capacity: many modest sites that hold water where flooding already concentrates, rather than a single large facility.',
      ],
    },
    {
      heading: 'Five-borough GIS screening',
      paragraphs: [
        'Stage 1 compares Neighborhood Tabulation Areas (NTAs) citywide and highlights a shortlist. Stage 2 zooms to a pilot neighborhood and stacks official and open datasets:',
      ],
      bullets: [
        '2020 Neighborhood Tabulation Areas for citywide context and the shortlist',
        'NYC Parks Properties and City-owned (COLP) parcels as candidate public land',
        'NYC Stormwater Flood Maps for modelled nuisance and deep flooding',
        'DEP Green Infrastructure assets already in the pilot envelope',
        '2020–2024 ACS 5-Year Estimates for tract population and median household income',
      ],
    },
    {
      heading: 'Why Brownsville',
      paragraphs: [
        'Brownsville (BK1602) is the selected pilot. It sits beside the NYC DEP Brownsville South Cloudburst Hub, so the map can compare that official project boundary with a wider set of flood-exposed public sites. Screening keeps 11 flood-exposed COLP records, then rolls 8 garden parcels into 4 community gardens so they are not double-counted. The remaining 3 COLP sites (1 open space and 2 vacant lots) stay separate. Together they are the 7 final Smart Hub candidates.',
      ],
    },
  ],
  credits: {
    heading: 'Data sources & team credits',
    sources: [
      'NYC Department of City Planning — 2020 Neighborhood Tabulation Areas and census tracts',
      'NYC Department of Citywide Administrative Services — City Owned and Leased Properties (COLP)',
      'NYC Parks — Parks Properties',
      'NYC Department of Environmental Protection — Green Infrastructure and Brownsville South Cloudburst Hub',
      'NYC Stormwater Flood Maps (dataset 9i7c-xyvv), moderate flood with current sea levels',
      'U.S. Census Bureau, 2020–2024 ACS 5-Year Estimates (B01003 total population, B19013 median household income)',
      'Team ArcGIS Pro layers in GIS_layers/, converted to WGS84 GeoJSON',
    ],
    teamNote:
      'Prototype built for the GIS and civic stormwater team. Replace this note with names, roles, and affiliations.',
    methods: [
      'Eleven flood-exposed city-owned (COLP) parcel records include 8 that sit on the 4 community gardens. Those garden parcels are not counted again. The other 3 records — 1 open space and 2 vacant lots — stay separate. Together with the 4 gardens, they are the 7 candidate sites.',
      'Official Brownsville, Cloudburst Hub, COLP, and candidate-site layers come from GIS_layers/ via scripts/convert_shapefiles.py (WGS84 GeoJSON in public/data/custom/). Supporting open-data layers come from scripts/fetch_data.py.',
      'Demographics use U.S. Census Bureau 2020–2024 ACS 5-Year Estimates. The Brownsville income figure is the mean of tract median household incomes, not a single household.',
      'Flood areas are the NYC Stormwater Flood Maps, moderate flood with current sea levels. Site overlap is the share of each public site that intersects that modelled flood layer.',
    ],
  },
};

export const referenceContent = {
  title: 'Reference sites',
  lead:
    'Seven Brownsville public sites. Each card shows flood exposure and a green infrastructure idea borrowed from a project that has already been built.',
  columns: [
    { key: 'siteId', label: 'Site ID' },
    { key: 'address', label: 'Address' },
    { key: 'stewardship', label: 'Managing organization / ownership' },
    { key: 'floodSummary', label: 'Area and flood overlap' },
    { key: 'currentUse', label: 'Current use' },
    { key: 'surfaceType', label: 'Surface type' },
    { key: 'availableSpace', label: 'Available space' },
    { key: 'cloudburstOverlap', label: 'Cloudburst overlap' },
    { key: 'recommendedIntervention', label: 'Recommended intervention' },
    { key: 'benchmarkReference', label: 'Benchmark reference' },
  ],
  sites: [
    {
      id: 'G1',
      siteId: 'G1',
      siteName: 'Amboy Street Garden',
      imageUrl: publicUrl('images/sites/G1.jpg'),
      sourceUrl: 'https://www.nycgovparks.org/opportunities/volunteer/group/amboy-street-garden',
      spaceType: 'Community Garden',
      address: '208 Amboy Street, Brooklyn, NY 11212',
      stewardship:
        'Local garden group / NYC Parks GreenThumb · NYC Parks jurisdiction; legal ownership to be verified',
      siteAreaM2: 1629.86,
      floodAreaM2: 1629.86,
      floodOverlapPct: 100,
      floodSummary: '1,629.9 m² site · 1,629.9 m² flood · 100% flood overlap',
      currentUse: 'Urban agriculture, community gardening and recreation',
      surfaceType: 'Mixed',
      availableSpace: 'Moderate',
      cloudburstOverlap: 'Outside South Cloudburst Hub',
      recommendedIntervention: 'Rainwater harvesting and reuse',
      benchmarkReference:
        'El Jardín del Pueblo (CG01), East New York, Brooklyn — conditional, priority score 10',
      match: ['amboy', '3035390051', '3035390001', '3035390002', '3035390048'],
    },
    {
      id: 'G2',
      siteId: 'G2',
      siteName: 'Fantasy Garden',
      imageUrl: publicUrl('images/sites/G2.jpg'),
      sourceUrl: 'https://www.nycgovparks.org/opportunities/volunteer/group/fantasy-garden',
      spaceType: 'Community Garden',
      address: '181 Legion Street, Brooklyn, NY 11212',
      stewardship:
        'Local garden group / NYC Parks GreenThumb · NYC Parks jurisdiction; legal ownership to be verified',
      siteAreaM2: 921.38,
      floodAreaM2: 393.8,
      floodOverlapPct: 42.74,
      floodSummary: '921.4 m² site · 393.8 m² flood · 42.7% flood overlap',
      currentUse: 'Urban agriculture, community gardening, recreation and community events',
      surfaceType: 'Vegetated',
      availableSpace: 'Limited',
      cloudburstOverlap: 'Outside South Cloudburst Hub',
      recommendedIntervention:
        'Temporary green infrastructure and adaptable rainwater harvesting',
      benchmarkReference:
        'Hefpark — Tailor-Made Water (VL02), Rotterdam — conditional, priority score 10',
      match: ['fantasy', '3035530021', '181 legion'],
    },
    {
      id: 'G3',
      siteId: 'G3',
      siteName: 'Brownsville Community Farm (James McKeather)',
      imageUrl: publicUrl('images/sites/G3.jpg'),
      sourceUrl:
        'https://www.nycgovparks.org/opportunities/volunteer/group/brownsville-community-farm-james-mckeather',
      spaceType: 'Community Garden',
      address: '239 Herzl Street, Brooklyn, NY 11212',
      stewardship:
        'Local garden group / NYC Parks GreenThumb · NYC Parks jurisdiction; legal ownership to be verified',
      siteAreaM2: 509.43,
      floodAreaM2: 336.93,
      floodOverlapPct: 66.14,
      floodSummary: '509.4 m² site · 336.9 m² flood · 66.1% flood overlap',
      currentUse:
        'Community gardening and apparent urban agriculture. Current cultivation activity requires verification.',
      surfaceType: 'Mixed',
      availableSpace: 'Limited',
      cloudburstOverlap: 'Outside South Cloudburst Hub',
      recommendedIntervention:
        'Temporary green infrastructure and adaptable rainwater harvesting',
      benchmarkReference:
        'Hefpark — Tailor-Made Water (VL02), Rotterdam — conditional, priority score 10',
      match: ['brownsville community farm', 'mckeather', '3035560012', '3035560011'],
    },
    {
      id: 'G4',
      siteId: 'G4',
      siteName: 'Isabahlia Community Garden',
      imageUrl: publicUrl('images/sites/G4.jpg'),
      sourceUrl: 'https://www.nycgovparks.org/opportunities/volunteer/group/isabahlia-community-garden',
      spaceType: 'Community Garden',
      address: '615 Saratoga Avenue, Brooklyn, NY 11212',
      stewardship:
        'Local garden group / NYC Parks GreenThumb · NYC Parks jurisdiction; legal ownership to be verified',
      siteAreaM2: 238.55,
      floodAreaM2: 185.45,
      floodOverlapPct: 77.74,
      floodSummary: '238.6 m² site · 185.5 m² flood · 77.7% flood overlap',
      currentUse:
        'Urban agriculture, community gardening, recreation, composting and recorded chicken keeping',
      surfaceType: 'Unknown',
      availableSpace: 'Limited',
      cloudburstOverlap: 'Outside South Cloudburst Hub',
      recommendedIntervention:
        'Temporary green infrastructure and adaptable rainwater harvesting',
      benchmarkReference:
        'Hefpark — Tailor-Made Water (VL02), Rotterdam — conditional, priority score 10',
      match: ['isabahlia', '3035370019', '3003537019', '615 saratoga'],
    },
    {
      id: 'P1',
      siteId: 'P1',
      siteName: "Sutter Avenue – Carter G. Woodson Children's Park (Pilot Parcel)",
      imageUrl: null,
      sourceUrl: 'https://zola.planninglabs.nyc/l/lot/3/3743/35',
      spaceType: 'Open Space',
      address: 'Sutter Avenue near Christopher Avenue, Brooklyn, NY 11212',
      stewardship: 'NYC Department of Parks and Recreation · City-owned property',
      siteAreaM2: 254.76,
      floodAreaM2: 250.87,
      floodOverlapPct: 98.47,
      floodSummary: '254.8 m² site · 250.9 m² flood · 98.5% flood overlap',
      currentUse: 'Outdoor recreation and playground area associated with an existing public park',
      surfaceType: 'Mixed',
      availableSpace: 'Moderate',
      cloudburstOverlap: 'Outside South Cloudburst Hub',
      recommendedIntervention: 'Integrated rain gardens and tree trenches',
      benchmarkReference:
        'Waterloo Playground (OS01), Philadelphia — conditional, priority score 10',
      match: ['woodson', '3037430035', 'sutter avenue'],
    },
    {
      id: 'R1',
      siteId: 'R1',
      siteName: 'Riverdale Avenue',
      imageUrl: null,
      sourceUrl: 'https://zola.planninglabs.nyc/l/lot/3/3590/40',
      spaceType: 'Vacant Land',
      address: 'Riverdale Avenue and Thatford Avenue, Brooklyn, NY 11212',
      stewardship: 'Responsible city agency to be verified · City-owned property',
      siteAreaM2: 240.52,
      floodAreaM2: 106.48,
      floodOverlapPct: 44.27,
      floodSummary: '240.5 m² site · 106.5 m² flood · 44.3% flood overlap',
      currentUse: 'Vacant land with existing vegetation and no visible buildings',
      surfaceType: 'Vegetated',
      availableSpace: 'Moderate',
      cloudburstOverlap: 'Inside South Cloudburst Hub',
      recommendedIntervention: 'Vacant lot greening and shallow rain gardens',
      benchmarkReference:
        'Slavic Village Vacant Lot Renewal (VL01), Cleveland — conditional, priority score 10',
      match: ['riverdale', '3035900040'],
    },
    {
      id: 'R2',
      siteId: 'R2',
      siteName: 'Thatford Avenue',
      imageUrl: null,
      sourceUrl: 'https://zola.planninglabs.nyc/l/lot/3/3627/55',
      spaceType: 'Vacant Land',
      address: 'Thatford Avenue, Brooklyn, NY 11212',
      stewardship: 'Responsible city agency to be verified · City-owned property',
      siteAreaM2: 218.72,
      floodAreaM2: 202.95,
      floodOverlapPct: 92.79,
      floodSummary: '218.7 m² site · 203.0 m² flood · 92.8% flood overlap',
      currentUse: 'Registered vacant land. Possible existing structures visible in aerial imagery.',
      surfaceType: 'Unknown',
      availableSpace: 'Unknown',
      cloudburstOverlap: 'Inside South Cloudburst Hub',
      recommendedIntervention: 'Vacant lot greening and shallow rain gardens',
      benchmarkReference:
        'Slavic Village Vacant Lot Renewal (VL01), Cleveland — conditional, priority score 10',
      match: ['thatford', '3036270055'],
    },
  ],
};

export function findInventorySite(properties = {}) {
  const blob = [
    properties.site_id,
    properties.site_name,
    properties.name,
    properties.parcel_name,
    properties.address,
    properties.ADDRESS,
    properties.bbl,
    properties.BBL,
    properties.bbl_list,
  ]
    .filter((value) => value != null && value !== '')
    .join(' ')
    .toLowerCase();
  if (!blob.trim()) return null;
  const ranked = [...referenceContent.sites].sort(
    (a, b) => Math.max(...b.match.map((token) => token.length)) - Math.max(...a.match.map((token) => token.length)),
  );
  return ranked.find((site) => site.match.some((token) => blob.includes(token.toLowerCase()))) || null;
}

export const resultsContent = {
  title: 'Results',
  lead:
    'Screening narrowed a citywide shortlist to a Brownsville pilot, then reconciled flood-exposed public land into seven non-overlapping Smart Hub candidates.',
  cards: [
    {
      label: 'Shortlisted neighborhoods',
      value: '5',
      detail: 'Citywide NTA screening; Brownsville selected as the pilot',
    },
    {
      label: 'COLP records → final sites',
      value: '11 → 7',
      detail: '8 garden parcels roll into 4 gardens; 3 COLP sites stay separate',
    },
    {
      label: 'Outside the Cloudburst Hub',
      value: '5 of 7',
      detail: 'Distributed rainwater harvesting beyond the DEP project boundary',
    },
    {
      label: 'Pilot census tracts',
      value: '14',
      detail: 'ACS 2020–2024 population and median household income',
    },
  ],
  findings: [
    'Brownsville is the Stage 2 pilot. The other four shortlisted neighborhoods are Staten Island NTAs: Annadale–Huguenot–Prince’s Bay–Woodrow, New Dorp–Midland Beach, Great Kills–Eltingville, and Todt Hill–Emerson Hill–Lighthouse Hill–Manor Heights.',
    'Brownsville has 11 flood-exposed COLP records. Eight of those parcels overlap the four community gardens and are not counted again. The other three—one open space and two vacant lots—are analyzed separately. With the four gardens, that is seven non-overlapping sites.',
    'Five of the seven final sites sit outside the NYC DEP Brownsville South Cloudburst Hub boundary. Those sites show room for distributed rainwater harvesting beyond the official hub footprint. The two vacant lots fall inside the boundary.',
    'The 14 Brownsville pilot tracts provide the equity context: total population and median household income from the U.S. Census Bureau, 2020–2024 ACS 5-Year Estimates.',
  ],
  viewMapLabel: 'View Candidate Sites on Map',
  viewMapDetail: 'Opens the Brownsville pilot with the seven Smart Hub candidates.',
};
