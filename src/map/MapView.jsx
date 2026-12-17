import { useEffect, useRef } from 'react';
import maplibregl from 'maplibre-gl';
import {
  BASEMAP_STYLE_URL,
  BROWNSVILLE_CENTER,
  BROWNSVILLE_ZOOM,
  NYC_CENTER,
  NYC_ZOOM,
  STAGES,
} from '../lib/constants.js';
import { EMPTY_COLLECTION, collectionBounds } from '../lib/geo.js';
import { floodMeterHtml } from '../lib/floodCopy.js';
import { escapeHtml } from '../lib/format.js';
import { buildSelection } from '../lib/selection.js';
import { COLORS } from '../lib/constants.js';
import { TRACT_MODES, buildTractFillColorExpression } from '../lib/tracts.js';
import { INTERACTIVE_LAYERS, SOURCE_IDS, buildMapStyle } from './style.js';

const HUB_MARKER_LAYERS = new Set([
  'hubs-garden-marker',
  'hubs-open-marker',
  'hubs-vacant-marker',
]);

const LAYER_VISIBILITY = [
  { key: 'ntas', layers: ['ntas-fill', 'ntas-line'] },
  { key: 'candidates', layers: ['candidates-fill', 'candidates-line'] },
  { key: 'flood', layers: ['flood-fill-nuisance', 'flood-fill-deep', 'flood-line'] },
  {
    key: 'brownsvilleBoundary',
    layers: [
      'city-mask-fill',
      'brownsville-boundary-fill',
      'brownsville-boundary-casing',
      'brownsville-boundary-line',
    ],
  },
  { key: 'parks', layers: ['parks-fill', 'parks-line'] },
  { key: 'colpAll', layers: ['colp-all-circle'] },
  { key: 'colpFinal', layers: ['colp-final-circle'] },
  { key: 'gi', layers: ['gi-circle'] },
  { key: 'tracts', layers: ['tracts-fill', 'tracts-line'] },
  { key: 'hub', layers: ['hub-boundary-fill', 'hub-boundary-line'] },
  {
    key: 'hubsGardens',
    layers: ['hubs-garden-fill', 'hubs-garden-line', 'hubs-garden-shadow', 'hubs-garden-marker'],
  },
  {
    key: 'hubsOpenSpace',
    layers: ['hubs-open-fill', 'hubs-open-line', 'hubs-open-shadow', 'hubs-open-marker'],
  },
  { key: 'hubsVacant', layers: ['hubs-vacant-shadow', 'hubs-vacant-marker'] },
];

const STAGE_LAYERS = {
  city: new Set(['ntas', 'candidates']),
  pilot: new Set([
    'flood',
    'brownsvilleBoundary',
    'parks',
    'colpAll',
    'colpFinal',
    'gi',
    'tracts',
    'hub',
    'hubsGardens',
    'hubsOpenSpace',
    'hubsVacant',
  ]),
};

const CITY_FRAME = [-74.26, 40.49, -73.7, 40.92];

function cityPadding() {
  if (window.innerWidth <= 760) {
    return { top: 64, bottom: 220, left: 16, right: 16 };
  }
  return { top: 48, bottom: 48, left: 480, right: 56 };
}

function fitCityView(map, candidates, animate) {
  const bounds = collectionBounds(candidates);
  const box = bounds
    ? [[bounds[0], bounds[1]], [bounds[2], bounds[3]]]
    : [[CITY_FRAME[0], CITY_FRAME[1]], [CITY_FRAME[2], CITY_FRAME[3]]];
  map.fitBounds(box, {
    padding: cityPadding(),
    duration: animate ? 1400 : 0,
    essential: true,
    maxZoom: 12,
  });
}

function setLayerVisibility(map, layerId, show) {
  if (!map.getLayer(layerId)) return;
  map.setLayoutProperty(layerId, 'visibility', show ? 'visible' : 'none');
}

function applyVisibility(map, stage, visibility, tractMode = TRACT_MODES.outline) {
  const active = STAGE_LAYERS[stage] || STAGE_LAYERS.city;
  LAYER_VISIBILITY.forEach(({ key, layers }) => {
    const show = active.has(key) && Boolean(visibility[key]);
    layers.forEach((layerId) => {
      if (key === 'tracts' && layerId === 'tracts-fill') {
        // Outlines-only mode keeps the fill hidden; choropleth modes show fill + line.
        setLayerVisibility(map, layerId, show && tractMode !== TRACT_MODES.outline);
        return;
      }
      setLayerVisibility(map, layerId, show);
    });
  });
}

function applyTractChoropleth(map, collection, tractMode) {
  if (!map.getLayer('tracts-fill')) return;
  if (tractMode === TRACT_MODES.outline) {
    map.setPaintProperty('tracts-fill', 'fill-color', COLORS.tractOutlineFill);
    map.setPaintProperty('tracts-line', 'line-dasharray', [3, 2]);
    map.setPaintProperty('tracts-line', 'line-width', 0.95);
    return;
  }
  map.setPaintProperty(
    'tracts-fill',
    'fill-color',
    buildTractFillColorExpression(collection, tractMode),
  );
  // Solid outline for choropleth readability (null clears the dashed outline style).
  map.setPaintProperty('tracts-line', 'line-dasharray', null);
  map.setPaintProperty('tracts-line', 'line-width', 1.15);
}

function popupHtml(selection) {
  const rows = (selection.rows || [])
    .filter((item) => item.value && item.value !== 'Not listed')
    .slice(0, 5)
    .map(
      (item) =>
        `<div class="popup-row"><span>${escapeHtml(item.label)}</span><strong>${escapeHtml(item.value)}</strong></div>`,
    )
    .join('');
  return `<div class="map-popup"><p>${escapeHtml(selection.badge)}</p><h3>${escapeHtml(selection.title)}</h3>${floodMeterHtml(selection.floodImpact)}${rows}</div>`;
}

export default function MapView({
  data,
  stage,
  visibility,
  tractMode = TRACT_MODES.outline,
  selection,
  onSelect,
  onStageChange,
  onRecommendSite,
  viewReset = 0,
  resetTarget = 'city',
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const popupRef = useRef(null);
  const loadedRef = useRef(false);
  const stageRef = useRef(stage);
  const visibilityRef = useRef(visibility);
  const tractModeRef = useRef(tractMode);
  const dataRef = useRef(data);
  const onSelectRef = useRef(onSelect);
  const onStageChangeRef = useRef(onStageChange);
  const onRecommendSiteRef = useRef(onRecommendSite);
  const resetTargetRef = useRef(resetTarget);
  const previousStageRef = useRef(stage);

  stageRef.current = stage;
  visibilityRef.current = visibility;
  tractModeRef.current = tractMode;
  dataRef.current = data;
  onSelectRef.current = onSelect;
  onStageChangeRef.current = onStageChange;
  onRecommendSiteRef.current = onRecommendSite;
  resetTargetRef.current = resetTarget;

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return undefined;

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: BASEMAP_STYLE_URL,
      center: NYC_CENTER,
      zoom: NYC_ZOOM,
      attributionControl: { compact: true },
    });
    mapRef.current = map;
    window.__smartStormwaterMap = map;

    map.addControl(new maplibregl.NavigationControl({ visualizePitch: false }), 'top-right');
    map.addControl(new maplibregl.ScaleControl({ maxWidth: 120, unit: 'imperial' }), 'top-right');

    map.on('load', () => {
      const overlay = buildMapStyle();
      Object.entries(overlay.sources).forEach(([sourceId, source]) => {
        if (!map.getSource(sourceId)) map.addSource(sourceId, source);
      });
      overlay.layers.forEach((layer) => {
        if (!map.getLayer(layer.id)) map.addLayer(layer);
      });
      loadedRef.current = true;
      Object.entries(dataRef.current || {}).forEach(([sourceId, collection]) => {
        const source = map.getSource(sourceId);
        if (source) source.setData(collection || EMPTY_COLLECTION);
      });
      applyVisibility(map, stageRef.current, visibilityRef.current, tractModeRef.current);
      applyTractChoropleth(map, dataRef.current?.tracts, tractModeRef.current);
      if (stageRef.current === STAGES.city) {
        fitCityView(map, dataRef.current?.candidates, false);
      }
    });

    map.on('click', (event) => {
      const presentLayers = INTERACTIVE_LAYERS.filter((layerId) => {
        if (!map.getLayer(layerId)) return false;
        return map.getLayoutProperty(layerId, 'visibility') !== 'none';
      });
      const features = map.queryRenderedFeatures(event.point, { layers: presentLayers });
      if (!features.length) {
        onSelectRef.current(null);
        popupRef.current?.remove();
        popupRef.current = null;
        return;
      }
      // Prefer ACS tracts over large envelope/flood fills when both are hit.
      const envelopeLayerIds = new Set([
        'brownsville-boundary-fill',
        'flood-fill-deep',
        'flood-fill-nuisance',
      ]);
      const markerHit = features.find((item) => HUB_MARKER_LAYERS.has(item.layer?.id));
      let feature = markerHit || features[0];
      if (!markerHit && envelopeLayerIds.has(feature.layer?.id)) {
        const tractHit = features.find((item) =>
          String(item.layer?.id || '').startsWith('tracts-'),
        );
        if (tractHit) feature = tractHit;
      }
      const nextSelection = buildSelection(feature.layer.id, feature);
      onSelectRef.current(nextSelection);

      popupRef.current?.remove();
      popupRef.current = new maplibregl.Popup({
        closeButton: true,
        closeOnClick: true,
        maxWidth: '340px',
        offset: 14,
      })
        .setLngLat(event.lngLat)
        .setHTML(popupHtml(nextSelection))
        .addTo(map);

      if (HUB_MARKER_LAYERS.has(feature.layer?.id) && nextSelection?.siteId) {
        onRecommendSiteRef.current?.(nextSelection.siteId);
      }

      if (
        stageRef.current === STAGES.city &&
        nextSelection.kind === 'candidate' &&
        nextSelection.action === 'pilot'
      ) {
        onStageChangeRef.current(STAGES.pilot);
      }
    });

    INTERACTIVE_LAYERS.forEach((layerId) => {
      map.on('mouseenter', layerId, () => {
        map.getCanvas().style.cursor = 'pointer';
      });
      map.on('mouseleave', layerId, () => {
        map.getCanvas().style.cursor = '';
      });
    });

    const handleError = (event) => {
      console.warn('MapLibre:', event?.error?.message || event);
    };
    map.on('error', handleError);

    return () => {
      map.off('error', handleError);
      popupRef.current?.remove();
      map.remove();
      delete window.__smartStormwaterMap;
      mapRef.current = null;
      loadedRef.current = false;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loadedRef.current) return;
    if (stageRef.current === STAGES.city && collectionBounds(data?.candidates)) {
      fitCityView(map, data.candidates, false);
    }
  }, [data?.candidates]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loadedRef.current) return;
    Object.entries(data || {}).forEach(([sourceId, collection]) => {
      const source = map.getSource(sourceId);
      if (source) source.setData(collection || EMPTY_COLLECTION);
    });
  }, [data]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loadedRef.current) return;
    applyVisibility(map, stage, visibility, tractMode);
    applyTractChoropleth(map, data?.tracts, tractMode);
  }, [stage, visibility, tractMode, data]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loadedRef.current) return;
    if (previousStageRef.current === stage) return;
    previousStageRef.current = stage;
    popupRef.current?.remove();
    popupRef.current = null;

    if (stage === STAGES.pilot) {
      map.flyTo({
        center: BROWNSVILLE_CENTER,
        zoom: BROWNSVILLE_ZOOM,
        duration: 2400,
        essential: true,
        curve: 1.35,
      });
    } else {
      fitCityView(map, dataRef.current?.candidates, true);
    }
  }, [stage]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loadedRef.current || !viewReset) return;
    if (resetTargetRef.current === 'city') {
      fitCityView(map, dataRef.current?.candidates, true);
      return;
    }
    map.flyTo({
      center: BROWNSVILLE_CENTER,
      zoom: BROWNSVILLE_ZOOM,
      duration: 1400,
      essential: true,
    });
  }, [viewReset]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !loadedRef.current) return;
    const source = map.getSource(SOURCE_IDS.selection);
    if (!source) return;
    if (selection?.feature) {
      source.setData({
        type: 'FeatureCollection',
        features: [selection.feature],
      });
    } else {
      source.setData(EMPTY_COLLECTION);
      popupRef.current?.remove();
      popupRef.current = null;
    }
  }, [selection]);

  return <div ref={containerRef} className="map-container" aria-label="Interactive stormwater map" />;
}
