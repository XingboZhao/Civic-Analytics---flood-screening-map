export const EMPTY_COLLECTION = {
  type: 'FeatureCollection',
  features: [],
};

export function featuresOf(collection) {
  return Array.isArray(collection?.features) ? collection.features : [];
}

export function countFeatures(collection) {
  return featuresOf(collection).length;
}

function walkCoordinates(coordinates, visit) {
  if (!Array.isArray(coordinates)) return;
  if (coordinates.length >= 2 && typeof coordinates[0] === 'number') {
    visit(coordinates[0], coordinates[1]);
    return;
  }
  coordinates.forEach((item) => walkCoordinates(item, visit));
}

export function geometryBounds(geometry) {
  if (!geometry?.coordinates) return null;
  let west = Infinity;
  let south = Infinity;
  let east = -Infinity;
  let north = -Infinity;
  walkCoordinates(geometry.coordinates, (lon, lat) => {
    west = Math.min(west, lon);
    south = Math.min(south, lat);
    east = Math.max(east, lon);
    north = Math.max(north, lat);
  });
  if (!Number.isFinite(west)) return null;
  return [west, south, east, north];
}

export function collectionBounds(collection) {
  const bounds = featuresOf(collection)
    .map((feature) => geometryBounds(feature.geometry))
    .filter(Boolean);
  if (!bounds.length) return null;
  return [
    Math.min(...bounds.map((item) => item[0])),
    Math.min(...bounds.map((item) => item[1])),
    Math.max(...bounds.map((item) => item[2])),
    Math.max(...bounds.map((item) => item[3])),
  ];
}

export function geometryCentroid(geometry) {
  const bounds = geometryBounds(geometry);
  if (!bounds) return null;
  return [(bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2];
}

function ringContains(lon, lat, ring) {
  let inside = false;
  for (let index = 0; index < ring.length; index += 1) {
    const [x1, y1] = ring[index];
    const [x2, y2] = ring[(index + 1) % ring.length];
    if ((y1 > lat) === (y2 > lat)) continue;
    const xAtLat = ((x2 - x1) * (lat - y1)) / (y2 - y1) + x1;
    if (lon < xAtLat) inside = !inside;
  }
  return inside;
}

function polygonContains(lon, lat, rings) {
  if (!rings?.length || !ringContains(lon, lat, rings[0])) return false;
  return !rings.slice(1).some((hole) => ringContains(lon, lat, hole));
}

export function pointInGeometry(lon, lat, geometry) {
  if (!geometry) return false;
  if (geometry.type === 'Polygon') return polygonContains(lon, lat, geometry.coordinates);
  if (geometry.type === 'MultiPolygon') {
    return geometry.coordinates.some((polygon) => polygonContains(lon, lat, polygon));
  }
  return false;
}

function ringArea(ring) {
  let sum = 0;
  for (let index = 0; index < ring.length - 1; index += 1) {
    sum += ring[index][0] * ring[index + 1][1] - ring[index + 1][0] * ring[index][1];
  }
  return sum;
}

function orientRing(ring, clockwise) {
  const isClockwise = ringArea(ring) < 0;
  if (isClockwise === clockwise) return ring;
  return [...ring].reverse();
}

function exteriorRings(geometry) {
  if (!geometry) return [];
  if (geometry.type === 'Polygon') return geometry.coordinates[0] ? [geometry.coordinates[0]] : [];
  if (geometry.type === 'MultiPolygon') {
    return geometry.coordinates.map((polygon) => polygon[0]).filter(Boolean);
  }
  return [];
}

/** Dark veil with the pilot boundary cut out, so the neighborhood reads as the subject. */
export function spotlightMask(boundary) {
  const holes = featuresOf(boundary).flatMap((feature) => exteriorRings(feature.geometry));
  if (!holes.length) return EMPTY_COLLECTION;
  const shell = orientRing(
    [
      [-74.4, 40.42],
      [-73.6, 40.42],
      [-73.6, 40.98],
      [-74.4, 40.98],
      [-74.4, 40.42],
    ],
    false,
  );
  return {
    type: 'FeatureCollection',
    features: [
      {
        type: 'Feature',
        properties: { role: 'spotlight-mask' },
        geometry: {
          type: 'Polygon',
          coordinates: [shell, ...holes.map((ring) => orientRing(ring, true))],
        },
      },
    ],
  };
}

function featurePoint(feature) {
  const geometry = feature?.geometry;
  if (geometry?.type === 'Point' && Array.isArray(geometry.coordinates)) return geometry.coordinates;
  return geometryCentroid(geometry);
}

/** Copy point features with an in_brownsville flag. Does not mutate the source collection. */
export function tagPointsInsideBoundary(collection, boundary) {
  const geometry = featuresOf(boundary)[0]?.geometry;
  if (!geometry) return collection || EMPTY_COLLECTION;
  return {
    type: 'FeatureCollection',
    features: featuresOf(collection).map((feature) => {
      const point = featurePoint(feature);
      const inside = point ? pointInGeometry(point[0], point[1], geometry) : false;
      return {
        ...feature,
        properties: { ...(feature.properties || {}), in_brownsville: inside },
      };
    }),
  };
}

/** One point per hub candidate so polygon sites and vacant lots share a marker. */
export function hubMarkerCollection(hubs) {
  return {
    type: 'FeatureCollection',
    features: featuresOf(hubs)
      .map((feature) => {
        const center = featurePoint(feature);
        if (!center) return null;
        return {
          type: 'Feature',
          properties: { ...(feature.properties || {}) },
          geometry: { type: 'Point', coordinates: center },
        };
      })
      .filter(Boolean),
  };
}
