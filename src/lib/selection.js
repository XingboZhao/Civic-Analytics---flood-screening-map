import { findInventorySite } from '../data/projectTabsContent.js';
import {
  cleanText,
  formatAcres,
  formatBoolean,
  formatCurrency,
  formatResidents,
  formatShare,
  titleCase,
} from './format.js';

function row(label, value) {
  return { label, value: cleanText(value) };
}

/** MapLibre stringifies nested GeoJSON arrays; coerce back for display. */
function formatList(value) {
  if (value == null || value === '') return null;
  if (Array.isArray(value)) return value.filter((item) => item != null && item !== '').join(', ');
  if (typeof value === 'string') {
    const trimmed = value.trim();
    if (trimmed.startsWith('[')) {
      try {
        const parsed = JSON.parse(trimmed);
        if (Array.isArray(parsed)) {
          return parsed.filter((item) => item != null && item !== '').join(', ');
        }
      } catch {
        /* fall through */
      }
    }
    return trimmed;
  }
  return String(value);
}

export function candidateSelection(feature) {
  const properties = feature?.properties || {};
  const isPilot = properties.screening_status === 'pilot_selected';
  return {
    kind: 'candidate',
    title: cleanText(properties.ntaname, 'Candidate neighborhood'),
    badge: isPilot ? 'Selected pilot' : 'Shortlisted candidate',
    action: isPilot ? 'pilot' : null,
    rows: [
      row('Borough', properties.borough),
      row('2020 NTA code', properties.nta2020),
      row('Community district', properties.cdtaname),
      row('Screening status', isPilot ? 'Selected for Brownsville pilot' : 'Shortlisted'),
      row('Parks', properties.parks_count),
      row('COLP', properties.colp_count),
    ],
    note:
      properties.exposure_source ||
      'Screening status comes from the team shortlist matched to DCP 2020 NTAs.',
    feature,
  };
}

export function buildSelection(layerId, feature) {
  const properties = feature?.properties || {};

  if (layerId.startsWith('candidates')) {
    if (properties.nta2020 === 'BK1602') {
      const base = candidateSelection(feature);
      return {
        ...base,
        title: 'Brownsville',
        badge: 'Selected pilot',
        action: 'pilot',
        rows: [...base.rows, row('Pilot focus', 'Smart Stormwater Hub prototype')],
      };
    }
    return candidateSelection(feature);
  }

  if (layerId.startsWith('ntas')) {
    return {
      kind: 'nta',
      title: cleanText(properties.ntaname, 'Neighborhood Tabulation Area'),
      badge: '2020 NTA',
      rows: [
        row('Borough', properties.boroname),
        row('2020 NTA code', properties.nta2020),
        row('Community district', properties.cdtaname),
      ],
      note: 'Citywide context layer from the Department of City Planning.',
      feature,
    };
  }

  if (layerId.startsWith('flood')) {
    return {
      kind: 'flood',
      title: cleanText(properties.flooding_category, 'Modelled flood area'),
      badge: properties.placeholder ? 'Placeholder flood geometry' : 'Modelled stormwater flood',
      rows: [
        row('Scenario', properties.scenario),
        row('Category', properties.flooding_category),
        row('Source dataset', properties.source_dataset),
      ],
      note:
        properties.source_note ||
        'Modeled area from the NYC Stormwater Flood Maps; use for screening and discussion.',
      feature,
    };
  }

  if (layerId.startsWith('parks')) {
    const exposed = properties.flood_exposed === true;
    return {
      kind: 'park',
      title: cleanText(properties.signname || properties.name311, 'NYC Parks property'),
      badge: exposed ? 'Intersects modelled flood area' : 'NYC Parks property',
      rows: [
        row('Type', properties.typecategory),
        row('Area', formatAcres(properties.acres)),
        row('Property ID', properties.gispropnum),
        row('Address', properties.address),
        row('Share in flood area', formatShare(properties.flood_share_planar)),
      ],
      note: exposed
        ? 'The park polygon intersects the modelled stormwater flood layer in the pilot envelope.'
        : 'The park polygon is in the pilot envelope and does not intersect the modelled flood layer.',
      feature,
    };
  }

  if (layerId.startsWith('colp-all')) {
    return {
      kind: 'colp-all',
      title: cleanText(properties.site_name || properties.PARCELNAME || properties.ADDRESS, 'Flood-exposed COLP site'),
      badge: 'Flood-exposed COLP record',
      rows: [
        row('Agency', properties.AGENCY || properties.agency),
        row('Use', properties.USETYPE || properties.use_type),
        row('Space type', properties.space_type_label),
        row('Address', properties.ADDRESS || properties.address),
        row('BBL', properties.BBL || properties.bbl),
        row('Category', properties.EXCATDESC),
        row('Inside Cloudburst Hub', formatBoolean(properties.in_cloudburst_hub)),
      ],
      note:
        properties.space_type === 'community_garden'
          ? 'This COLP parcel record is one of 8 garden parcels that roll up into the 4 community-garden Smart Hub candidates.'
          : 'One of 11 flood-exposed COLP records in Brownsville from the official team shapefile.',
      feature,
    };
  }

  if (layerId.startsWith('colp-final')) {
    return {
      kind: 'colp-final',
      title: cleanText(properties.site_name || properties.PARCELNAME || properties.ADDRESS, 'Separately analyzed COLP site'),
      badge: 'Separately analyzed COLP site',
      rows: [
        row('Agency', properties.AGENCY || properties.agency),
        row('Use', properties.USETYPE || properties.use_type),
        row('Space type', properties.space_type_label),
        row('Address', properties.ADDRESS || properties.address),
        row('BBL', properties.BBL || properties.bbl),
        row('Inside Cloudburst Hub', formatBoolean(properties.in_cloudburst_hub)),
      ],
      note:
        'Counted separately among the 3 non-garden COLP sites (1 open space + 2 vacant lots) to avoid double-counting the 4 community gardens.',
      feature,
    };
  }

  if (layerId.startsWith('gi')) {
    return {
      kind: 'gi',
      title: titleCase(properties.asset_type || 'Green infrastructure asset'),
      badge: 'DEP Green Infrastructure',
      rows: [
        row('Status', properties.status),
        row('Asset ID', properties.gi_id || properties.asset_id),
        row('Sewer type', properties.sewer_type),
        row('Outfall', properties.outfall),
        row('Program area', properties.program_ar),
      ],
      note: 'Existing DEP green infrastructure asset in the pilot envelope.',
      feature,
    };
  }

  if (layerId.startsWith('hub-boundary') || layerId.startsWith('brownsville-boundary')) {
    const isHub = layerId.startsWith('hub-boundary');
    return {
      kind: isHub ? 'hub' : 'brownsville-boundary',
      title: cleanText(
        properties.name || properties.ntaname,
        isHub ? 'Brownsville South Cloudburst Hub' : 'Brownsville pilot boundary',
      ),
      badge: isHub ? 'Official Cloudburst Hub boundary' : 'Official Brownsville boundary',
      rows: [
        row('Status', properties.status || properties.geometry_status),
        row('NTA code', properties.nta2020),
        row('Community district', properties.cdtaname),
      ].filter((item) => item.value && item.value !== 'Not listed'),
      note: isHub
        ? 'Official team-traced NYC DEP Brownsville South Cloudburst Hub project boundary.'
        : 'Official Brownsville pilot boundary from the team GIS layer.',
      links: [
        properties.factsheet_url
          ? { label: 'DEP fact sheet', href: properties.factsheet_url }
          : null,
        properties.source_url
          ? { label: 'DEP Cloudburst page', href: properties.source_url }
          : null,
      ].filter(Boolean),
      feature,
    };
  }

  if (layerId.startsWith('hubs-')) {
    const inventory = findInventorySite(properties);
    const listSiteId =
      {
        'garden-1': 'G1',
        'garden-2': 'G3',
        'garden-3': 'G2',
        'garden-4': 'G4',
        P1: 'P1',
        'vacant-1': 'R1',
        'vacant-2': 'R2',
      }[properties.site_id] || inventory?.siteId || null;
    const outside = inventory
      ? inventory.cloudburstOverlap.startsWith('Outside')
      : properties.outside_hub === true;
    const floodOverlap = inventory
      ? `${Number(inventory.floodOverlapPct).toLocaleString('en-US', { maximumFractionDigits: 1 })}%`
      : properties.flood_pct != null
        ? `${Number(properties.flood_pct).toFixed(1)}%`
        : null;
    return {
      kind: 'smart-hub',
      siteId: listSiteId,
      title: cleanText(
        inventory?.siteName || properties.site_name || properties.name,
        'Smart Hub candidate',
      ),
      badge: inventory
        ? `${inventory.siteId} · ${inventory.spaceType} · ${outside ? 'outside hub' : 'inside hub'}`
        : `${properties.space_type_label || 'Hub candidate'} · ${outside ? 'outside hub' : 'inside hub'}`,
      rows: [
        row('Site ID', inventory?.siteId),
        row('Address', inventory?.address || properties.address),
        row('Flood overlap', inventory?.floodSummary || floodOverlap),
        row('Current use', inventory?.currentUse || properties.use_type),
        row('Surface type', inventory?.surfaceType),
        row('Available space', inventory?.availableSpace),
        row('Managing organization', inventory?.stewardship || properties.agency),
        row('Recommended intervention', inventory?.recommendedIntervention),
        row('Benchmark reference', inventory?.benchmarkReference),
        row('Hub relationship', inventory?.cloudburstOverlap || properties.hub_relation),
        row('BBL', properties.bbl || formatList(properties.bbl_list)),
      ],
      note: inventory
        ? 'Attributes from the Master Framework SITE INVENTORY. The intervention is the rank-1 option on THE LIST.'
        : properties.notes || properties.hub_reason || '',
      imageUrl: inventory?.imageUrl || null,
      links: inventory?.sourceUrl
        ? [{ label: 'View source', href: inventory.sourceUrl }]
        : [],
      feature,
    };
  }

  if (layerId.startsWith('tracts')) {
    const tractId = cleanText(properties.ctlabel || properties.tractce, 'Unknown');
    return {
      kind: 'tract',
      title: `Census tract ${tractId}`,
      badge: 'ACS 2020–2024 · census tract',
      rows: [
        row('Tract ID', tractId),
        row('GEOID', properties.geoid),
        row('Total population', formatResidents(properties.total_population)),
        row(
          'Median household income',
          formatCurrency(properties.median_household_income),
        ),
        row('NTA', properties.ntaname),
        row('Community district', properties.cdtaname),
      ],
      note:
        properties.acs_source ||
        'U.S. Census Bureau, 2020–2024 ACS 5-Year Estimates. Missing values reflect Census suppression.',
      feature,
    };
  }

  return {
    kind: 'feature',
    title: 'Map feature',
    badge: 'Selected',
    rows: [],
    note: '',
    feature,
  };
}
