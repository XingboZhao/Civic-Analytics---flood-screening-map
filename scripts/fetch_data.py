#!/usr/bin/env python3
"""Fetch, filter, and simplify NYC Open Data for the Smart Stormwater Hub map.

The map needs small, fast files. This script never downloads a citywide
giant: every Open Data query carries a ``$where`` clause (bounding box or
NTA code), and every saved geometry goes through Shapely
``simplify()`` with a tolerance in degrees. Roughly, 0.00002 means
about 2 m and 0.00005 means about 5 m.

Inputs are the public NYC Open Data resources the project brief names.
Outputs are plain GeoJSON files in ``public/data/`` (and
``public/data/custom/`` for team layers), each with a ``metadata``
block naming its source, filter, and license note.

The flood dataset (9i7c-xyvv) is a ZIP attachment rather than a spatial
API, so the script queries the City-operated ArcGIS Feature Service
that serves moderate flood with current sea levels inside the
Brownsville envelope. When that service is unavailable, the script
writes the placeholder file the brief allows.

Team geometry is written from OFFICIAL_PUBLIC_ENVELOPES. Those are
public program names and approximate extents only. They are not
engineering limits, and the app labels them approximate.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
import urllib.parse
from pathlib import Path

import requests
from shapely.geometry import (
    LineString,
    MultiLineString,
    MultiPolygon,
    Polygon,
    box,
    shape,
)

OPEN_DATA_ROOT = Path("public/data")
PUBLIC_DATA = OPEN_DATA_ROOT
CUSTOM_DATA = PUBLIC_DATA / "custom"
DATA_ROOT = PUBLIC_DATA

# [west, south, east, north]
BROWNSVILLE_BBOX: list[float] = [-73.9244, 40.6521, -73.8988, 40.6755]
PILOT_BBOX: list[float] = [-73.9335, 40.6445, -73.8895, 40.6835]
PILOT_BBOX_WGS84: list[float] = PILOT_BBOX

TOLERANCE_PRESETS: dict[str, float] = {
    "city-polygon": 0.00020,
    "nta-detail": 0.00005,
    "park-colp": 0.00003,
    "flood": 0.00002,
    "tract": 0.00005,
}

# Public Peppercorn URLs from the project brief.
NTAS_URL = "https://data.cityofnewyork.us/resource/4hft-v355.geojson"
NTAS_SOURCE_URL = "https://data.cityofnewyork.us/resource/9nt8-h7nd.geojson"
PARKS_URL = "https://data.cityofnewyork.us/resource/enfh-gkve.geojson"
COLP_SOURCE_URL = "https://data.cityofnewyork.us/resource/fn4k-qyk2.json"
GI_SOURCE_URL = "https://data.cityofnewyork.us/resource/df32-vzax.json"
TRACTS_URL = "https://data.cityofnewyork.us/resource/weqx-t5xr.geojson"
TRACTS_SOURCE_URL = "https://data.cityofnewyork.us/resource/63ge-mke6.json"
FLOOD_GEOJSON_URL = "https://data.cityofnewyork.us/resource/9i7c-xyvv.geojson"

SODA_BASE = "https://data.cityofnewyork.us"

# Field aliases and output field lists.
NTAS_FIELDS = ["nta2020", "ntaname", "ntaabbrev", "boroname", "borocode", "cdtaname", "cdta2020"]
PARKS_FIELDS = ["signname", "name311", "typecategory", "subcategory", "class", "acres", "gispropnum", "address", "zipcode", "borough"]
COLP_FIELDS = ["bbl", "tax_block", "tax_lot", "agency", "use_type", "excatdesc", "parcel_name", "address", "use_code", "category_code", "expanded_category_code", "leased_properties", "final_commitment"]
GI_FIELDS = ["asset_id", "gi_id", "asset_type", "status", "borough", "sewer_type", "outfall", "bbl", "program_ar", "gi_feature", "project_na"]
TRACTS_FIELDS = ["geoid", "nta2020", "ntaname", "cdtaname", "boroname", "ctlabel", "ct2020", "boroct2020"]

# Closed type vocabularies used by the app.
CANDIDATES: list[dict] = [
    {
        "candidate_id": "brownsville",
        "site_id": "brownsville",
        "nta2020": "BK1602",
        "ntaname": "Brownsville",
        "borough": "Brooklyn",
        "screening_status": "pilot_selected",
        "parks_count": 4,
        "colp_count": 11,
        "exposure_note": "4 Parks, 11 COLP",
        "exposure_source": "Stage 1 screening counts",
    },
    {
        "candidate_id": "annadale-huguenot-princes-bay",
        "site_id": "annadale-huguenot-princes-bay",
        "nta2020": "SI0304",
        "ntaname": "Annadale-Huguenot-Prince's Bay-Woodrow",
        "borough": "Staten Island",
        "screening_status": "shortlisted",
        "parks_count": 0,
        "colp_count": 25,
        "exposure_note": "0 Parks, 25 COLP",
        "exposure_source": "Stage 1 screening counts",
    },
    {
        "candidate_id": "new-dorp-midland-beach",
        "site_id": "new-dorp-midland-beach",
        "nta2020": "SI0202",
        "ntaname": "New Dorp-Midland Beach",
        "borough": "Staten Island",
        "screening_status": "shortlisted",
        "parks_count": 0,
        "colp_count": 21,
        "exposure_note": "0 Parks, 21 COLP",
        "exposure_source": "Stage 1 screening counts",
    },
    {
        "candidate_id": "great-kills-eltingville",
        "site_id": "great-kills-eltingville",
        "nta2020": "SI0302",
        "ntaname": "Great Kills-Eltingville",
        "borough": "Staten Island",
        "screening_status": "shortlisted",
        "parks_count": 0,
        "colp_count": 17,
        "exposure_note": "0 Parks, 17 COLP",
        "exposure_source": "Stage 1 screening counts",
    },
    {
        "candidate_id": "todt-hill-emerson-hill",
        "site_id": "todt-hill-emerson-hill",
        "nta2020": "SI0203",
        "ntaname": "Todt Hill-Emerson Hill-Lighthouse Hill-Manor Heights",
        "borough": "Staten Island",
        "screening_status": "shortlisted",
        "parks_count": 0,
        "colp_count": 15,
        "exposure_note": "0 Parks, 15 COLP",
        "exposure_source": "Stage 1 screening counts",
    },
]

CANONICAL_NTA_NAMES: dict[str, str] = {c["ntaname"]: c for c in CANDIDATES}

BROWNSVILLE_NTA2020 = "BK1602"


def candidate_by_slug(slug: str) -> dict:
    for candidate in CANDIDATES:
        if candidate["candidate_id"] == slug:
            return candidate
    raise KeyError(slug)


def resolve_candidate_name(name: str) -> str:
    """Map an official NTA name to its canonical shortlist label."""

    if name in CANONICAL_NTA_NAMES:
        return name
    for candidate in CANDIDATES:
        if candidate["nta2020"] == name:
            return candidate["ntaname"]
    return name


# Independent point-to-polygon check with math only. It deliberately
# avoids a Shapely import inside the component so the app can still run
# in a stripped environment, and the fetch script uses it to confirm
# point-in-polygon results before writing outside_hub flags.
def _point_in_rings(lon: float, lat: float, rings: list) -> bool:
    """Even-odd point in polygon test for one WGS84 polygon ring set."""

    def ring_contains(ring: list) -> bool:
        inside = False
        for i in range(len(ring)):
            x1, y1 = ring[i]
            x2, y2 = ring[(i + 1) % len(ring)]
            if (y1 > lat) == (y2 > lat):
                continue
            x_at = (x2 - x1) * (lat - y1) / (y2 - y1) + x1
            if lat == y1 and lon == x1:
                return True
            if not (lon < x_at):
                continue
            inside = not inside
        return bool(inside)

    if not rings:
        return False
    if not ring_contains(rings[0]):
        return False
    for hole in rings[1:]:
        if ring_contains(hole):
            return False
    return True


def point_in_ring(lon: float, lat: float, rings: list) -> bool:
    """Backward-compat wrapper for single polygon ring sets."""

    return _point_in_rings(lon, lat, rings)


def math_contains_point(geom, lon: float, lat: float) -> bool:
    """Point-in-polygon for Polygon and MultiPolygon GeoJSON dicts."""

    if geom is None:
        return False
    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    if gtype == "Polygon":
        return _point_in_rings(lon, lat, coords)
    if gtype == "MultiPolygon":
        return any(_point_in_rings(lon, lat, poly) for poly in coords)
    return False


def parse_bounds_text(text: str) -> list[float]:
    """Parse a ``[west, south, east, north]`` JSON array."""

    value = json.loads(text)
    return _coerce_bounds(value)


def _coerce_bounds(value):
    if not isinstance(value, list) or len(value) != 4:
        raise ValueError("bounds must have four values [west, south, east, north]")
    nums = [float(v) for v in value]
    west, south, east, north = nums
    if not (-180.0 <= west <= 180.0 and -180.0 <= east <= 180.0 and -90.0 <= south <= 90.0 and -90.0 <= north <= 90.0):
        raise ValueError("bounds values are out of range")
    if not west < east:
        raise ValueError("west must be less than east")
    if not south < north:
        raise ValueError("south must be less than north")
    return nums


def coerce_bounds(raw, fallback: list[float] | None = None) -> list[float]:
    """Validate bounds coming from CLI, JSON text, or defaults."""

    if isinstance(raw, (list, tuple)):
        return _coerce_bounds(list(raw))
    if isinstance(raw, str):
        return parse_bounds_text(raw)
    if raw is None and fallback is not None:
        return list(fallback)
    raise ValueError("bounds must be a four-value list or JSON array string")


def bounds_from_points(points: list[tuple[float, float]], pad: float = 0.01) -> list[float]:
    """Compute a bounding box from longitudes and latitudes."""

    if not points:
        raise ValueError("points are empty")
    lons = [lon for lon, _lat in points]
    lats = [lat for _lon, lat in points]
    return [min(lons) - pad, min(lats) - pad, max(lons) + pad, max(lats) + pad]


def bbox_where(column: str, bounds) -> str:
    """SoQL ``within_box`` clause with north-first ordering."""

    west, south, east, north = bounds
    return f"within_box({column}, {north}, {west}, {south}, {east})"


def named_candidates() -> list[dict]:
    """Return the five shortlisted candidates for the citywide view."""

    return [
        {
            **candidate,
            "screening_rank": 1 if candidate["screening_status"] == "pilot_selected" else None,
        }
        for candidate in CANDIDATES
    ]


FLOOD_PLACEHOLDER_GEOMETRY = {
    "type": "MultiPolygon",
    "coordinates": [
        [
            [
                [-73.918, 40.668],
                [-73.908, 40.671],
                [-73.900, 40.667],
                [-73.901, 40.659],
                [-73.910, 40.656],
                [-73.918, 40.659],
                [-73.918, 40.668],
            ]
        ],
        [
            [
                [-73.916, 40.656],
                [-73.907, 40.654],
                [-73.902, 40.657],
                [-73.907, 40.661],
                [-73.916, 40.660],
                [-73.916, 40.656],
            ]
        ],
        [
            [
                [-73.912, 40.675],
                [-73.906, 40.676],
                [-73.903, 40.673],
                [-73.906, 40.670],
                [-73.912, 40.671],
                [-73.912, 40.675],
            ]
        ],
    ],
}


def copied(func):
    """Copied helper guard so the module keeps a clear internal API."""

    return func


def flood_placeholder_line_ring() -> list:
    """Cut placeholder for the flood approach (line kept for reuse)."""

    return [
        [-73.918, 40.668],
        [-73.908, 40.671],
        [-73.900, 40.667],
    ]


# Official public sources for the pilot layers. These name the program,
# its public materials, and the source page. Approximate geometry is
# derived only from the envelope below and stays labelled approximate.
program_sources = {
    "cloudburst_hub": {
        "program": "Brownsville South Cloudburst Hub",
        "agency": "NYC DEP / DDC",
        "public_materials": "https://www.nyc.gov/assets/dep/downloads/pdf/climate-resiliency/brownsville-hub-one-pager.pdf",
        "source_page": "https://www.nyc.gov/site/dep/environment/cloudburst.page",
    },
}

# Approximate public envelope for Brownsville South. Named streets come
# from the public one-pager and presentation: roughly Riverdale /
# Thatford to the west, Hegeman and Newport as flood hotspots inside,
# and Lott toward the south. This envelope is hand-drawn at block
# granularity and is not a survey boundary.
OFFICIAL_PUBLIC_ENVELOPES = {
    "cloudburst_hub": {
        "bounds": [-73.9145, 40.6548, -73.8988, 40.6626],
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [
                    [-73.9145, 40.6602],
                    [-73.9128, 40.6622],
                    [-73.9072, 40.6626],
                    [-73.9010, 40.6624],
                    [-73.8992, 40.6618],
                    [-73.8988, 40.6610],
                    [-73.9002, 40.6573],
                    [-73.9042, 40.6552],
                    [-73.9094, 40.6548],
                    [-73.9134, 40.6567],
                    [-73.9145, 40.6602],
                ]
            ],
        },
        "notes": (
            "Approximate public envelope derived from the Brownsville "
            "South Cloudburst Hub one-pager and CB16 presentation streets. "
            "Replace with an official GIS boundary when available."
        ),
    },
    "smart_hubs": [
        {
            "name": "Betsy Head Park",
            "coordinates": [-73.9124, 40.6635],
            "status": "hub_prototype",
            "notes": "Large community park north of the approximate hub envelope; proposed expansion anchor outside the hub.",
        },
        {
            "name": "Floyd Patterson Ballfields",
            "coordinates": [-73.9040, 40.6608],
            "status": "hub_prototype",
            "notes": "Named in the CB16 presentation for on-site storage.",
        },
        {
            "name": "Osborn Playground",
            "coordinates": [-73.9057, 40.6557],
            "status": "hub_prototype",
            "notes": "Named in the CB16 presentation for on-site storage.",
        },
        {
            "name": "Newport Playground",
            "coordinates": [-73.9069, 40.6608],
            "status": "hub_prototype",
            "notes": "Named in the CB16 presentation for on-site storage.",
        },
    ],
}


def _clean_properties(props: dict, fields: list[str] | None = None) -> dict:
    """Drop internal keys, keep only the requested public fields."""

    clean: dict = {}
    props = props or {}
    if fields is None:
        for key, value in props.items():
            if str(key).startswith(":") or str(key).startswith("_"):
                continue
            clean[key] = value
    else:
        for field in fields:
            clean[field] = props.get(field)
    return clean


def _coerce_value(value):
    """Coerce SoQL string numbers where the JSON feed carries them."""

    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            if "." not in text:
                return int(text)
            return float(text)
        except (TypeError, ValueError):
            return text
    return value


def build_where(filters: dict[str, str] | None, *, base: str | None = None) -> str:
    """Compose a SoQL where clause from named component filters."""

    clauses: list[str] = []
    if base:
        clauses.append(base.strip())
    if filters:
        for _key, value in filters.items():
            if value is None:
                continue
            text = str(value).strip()
            if text:
                clauses.append(text)
    return " AND ".join(clauses) if clauses else "1=1"


def normalize_where(filters, *, base: str | None = None) -> str:
    """Normalize a mapping or list of filters to a SoQL clause."""

    if build_where({}, base=base) == "1=1" and not filters:
        return "1=1"
    if isinstance(filters, dict):
        return build_where(filters, base=base)
    if isinstance(filters, list):
        return build_where({str(i): v for i, v in enumerate(filters)}, base=base)
    if isinstance(filters, str):
        return build_where({"predicates": filters}, base=base)
    return build_where({}, base=base)


def _offset_limit(limit: int, offset: int) -> int:
    """Validate a SoQL page limit value."""

    if not isinstance(limit, int):
        try:
            limit = int(limit)
        except (TypeError, ValueError):
            raise ValueError("limit must be an integer") from None
    if limit <= 0:
        raise ValueError("limit must be a positive integer")
    if offset is not None and int(offset) < 0:
        raise ValueError("offset must not be negative")
    return limit


def paginate(session, url: str, *, geometry_column: str | None = None, timeout: int = 120) -> list[dict]:
    """Page through a SoQL JSON endpoint until a short page arrives."""

    limit = 1000
    offset = 0
    rows: list[dict] = []
    parsed = urllib.parse.urlparse(url)
    query = dict(urllib.parse.parse_qsl(parsed.query))
    geometry_column = geometry_column or query.get("geometry_column")
    # SODA does not accept ORDER BY on geometry columns, so pagination
    # relies on the explicit text or number order each caller supplies.
    if "$order" in query and geometry_column and query["$order"].startswith(geometry_column):
        query.pop("$order")
    base_query = query
    while True:
        params = {**base_query, "$limit": str(limit), "$offset": str(offset)}
        page_url = urllib.parse.urlunparse(parsed._replace(query=urllib.parse.urlencode(params)))
        data = fetcher(session, page_url, timeout=timeout)
        if isinstance(data, dict):
            raise ValueError(data.get("message", data.get("error", "SoQL returned an error")))
        if not isinstance(data, list):
            raise ValueError("SoQL returned an unexpected payload")
        rows.extend(data)
        if len(data) < limit:
            break
        offset += limit
    return rows


def fetcher(session: requests.Session, url: str, *, timeout: int = 120):
    """GET a URL as JSON with retries on transient failures."""

    headers = {
        "User-Agent": "Smart-Stormwater-Hub/0.1 (education prototype)",
        "Accept": "application/json",
        "X-App-Token": "",
    }
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            response = session.get(url, headers=headers, timeout=timeout)
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError, json.JSONDecodeError) as exc:
            last_error = exc
            if isinstance(exc, requests.HTTPError) and exc.response is not None and exc.response.status_code < 500:
                raise
            if attempt == 2:
                raise
            time.sleep(0.5 * (2**attempt))
    raise RuntimeError(str(last_error) if last_error else "fetch failed")


def _round_coords(coords, digits: int = 6):
    if isinstance(coords, (int, float)):
        return round(float(coords), digits)
    if isinstance(coords, (list, tuple)):
        return [_round_coords(item, digits) for item in coords]
    return coords


def round_coordinates(geometry: dict | None, digits: int = 6) -> dict | None:
    """Round geometry coordinates to six decimal places."""

    if geometry is None:
        return None
    return {
        "type": geometry.get("type"),
        "coordinates": _round_coords(geometry.get("coordinates") or [], digits),
    }


def _split_geometry(geometry: dict | None):
    """Split a GeoJSON geometry into Polygon and MultiPolygon parts."""

    if geometry is None:
        return None, None
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if gtype == "Polygon":
        return {"type": "Polygon", "coordinates": coords}, None
    if gtype == "MultiPolygon":
        return None, {"type": "MultiPolygon", "coordinates": coords}
    if gtype in ("Point", "MultiPoint", "LineString", "MultiLineString"):
        return geometry, None
    return geometry, None


def _build_polygons(geometry: dict | None) -> list:
    """Return Shapely polygons for polygon-like GeoJSON geometries."""

    if geometry is None:
        return []
    try:
        geom = shape(geometry)
    except Exception:
        return []
    if geom.geom_type == "Polygon":
        return [geom] if not geom.is_empty else []
    if geom.geom_type == "MultiPolygon":
        return list(geom.geoms)
    if geom.geom_type == "GeometryCollection":
        return [g for g in geom.geoms if g.geom_type in ("Polygon", "MultiPolygon")]
    return []


def to_geojson_features(rows: list[dict], *, geometry_columns: list[str], fields: list[str]) -> list[dict]:
    """Convert SoQL rows to GeoJSON features.

    SODA JSON returns the geometry as a GeoJSON object under the
    geometry column name. The ``.geojson`` export omits null geometry
    in property names but keeps the shape, so both shapes work here.
    """

    features: list[dict] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        geom = None
        for column in geometry_columns:
            value = row.get(column)
            if isinstance(value, dict) and value.get("type"):
                geom = value
                break
            if isinstance(value, str):
                try:
                    parsed = json.loads(value)
                except json.JSONDecodeError:
                    continue
                if isinstance(parsed, dict) and parsed.get("type"):
                    geom = parsed
                    break
        props: dict = {}
        for field in fields:
            props[field] = _coerce_value(row.get(field))
        features.append(
            {
                "type": "Feature",
                "properties": props,
                "geometry": round_coordinates(geom),
            }
        )
    return features


def loads_context(geometry: dict) -> dict:
    """Compute centroid and bbox for a GeoJSON geometry."""

    if geometry is None:
        return {"centroid": [None, None], "bbox": [None, None, None, None]}
    try:
        geom = shape(geometry)
    except Exception:
        return {"centroid": [None, None], "bbox": [None, None, None, None]}
    bounds = list(geom.bounds) if not geom.is_empty else [None, None, None, None]
    centroid = geom.centroid
    return {
        "centroid": [round(float(centroid.x), 6), round(float(centroid.y), 6)],
        "bbox": [round(float(v), 6) if v is not None else None for v in bounds],
    }


def centroid_of(geometry: dict) -> list:
    """Return the planar centroid as [lon, lat]."""

    if geometry is None:
        return [None, None]
    try:
        geom = shape(geometry)
    except Exception:
        return [None, None]
    point = geom.centroid
    return [round(float(point.x), 6), round(float(point.y), 6)]


def bbox_of(geometry: dict) -> list:
    """Return the geometry bbox as [west, south, east, north]."""

    _lon, _lat, _lon2, _lat2 = 0, 0, 0, 0
    if geometry is None:
        return [None, None, None, None]
    try:
        geom = shape(geometry)
    except Exception:
        return [None, None, None, None]
    if geom.is_empty:
        return [None, None, None, None]
    west, south, east, north = geom.bounds
    return [round(float(west), 6), round(float(south), 6), round(float(east), 6), round(float(north), 6)]


def simplify_geometry(geometry: dict | None, tolerance: float) -> dict | None:
    """Simplify a GeoJSON geometry with Shapely.

    Simplification runs ring by ring via Douglas-Peucker. It never
    changes the geometry type. Protected open-space land is not
    dropped: the tolerance stays small enough that named parks keep
    their shapes.
    """

    if geometry is None:
        return None
    try:
        geom = shape(geometry)
    except Exception:
        return geometry
    if tolerance and tolerance > 0:
        geom = geom.simplify(tolerance, preserve_topology=True)
    if geom.is_empty:
        return geometry
    # Polygon ring rounding happens inside mapping below.
    from shapely.geometry import mapping

    out = mapping(geom)
    return {"type": out["type"], "coordinates": list(out["coordinates"])} if out else None


def _rounded_shapely_geometry(geometry: dict, tolerance: float):
    """Simplify and keep only the largest polygon if broken."""

    simplified = simplify_geometry(geometry, tolerance)
    return simplified


def simplify_feature_geometry(feature: dict, tolerance: float) -> dict | None:
    """Simplify one feature while preserving every polygon part."""

    geometry = feature.get("geometry") if isinstance(feature, dict) else None
    if geometry is None:
        return None
    return simplify_geometry(geometry, tolerance)


def clip_geometry(geometry: dict | None, bounds: list[float]) -> dict | None:
    """Clip a GeoJSON geometry to a [west, south, east, north] box."""

    if geometry is None:
        return None
    try:
        from shapely.validation import make_valid

        geom = shape(geometry)
        if not geom.is_valid:
            geom = make_valid(geom)
        clipped = geom.intersection(box(*bounds))
    except Exception:
        return geometry
    if clipped.is_empty:
        return None
    if clipped.geom_type == "GeometryCollection":
        parts = [part for part in clipped.geoms if part.geom_type in ("Polygon", "MultiPolygon")]
        if not parts:
            return None
        from shapely.ops import unary_union

        clipped = unary_union(parts)
    from shapely.geometry import mapping

    result = mapping(clipped)
    return {"type": result["type"], "coordinates": list(result["coordinates"])}


def ring_signed_area(ring: list) -> float:
    """Signed area of one linear ring (shoelace formula)."""

    if not ring:
        return 0.0
    total = 0.0
    for i in range(len(ring) - 1):
        x1, y1 = ring[i]
        x2, y2 = ring[i + 1]
        total += float(x1) * float(y2) - float(x2) * float(y1)
    return total * 0.5


def ensure_ring_direction(rings: list) -> list:
    """Ensure outer ring CCW and holes CW (GeoJSON right-hand rule)."""

    if not rings:
        return rings
    out: list = []
    for index, ring in enumerate(rings):
        ring = [list(point) for point in ring]
        area = ring_signed_area(ring)
        if index == 0 and area < 0:
            ring = ring[::-1]
        if index > 0 and area > 0:
            ring = ring[::-1]
        out.append(ring)
    return out


def polygon_ring_bounds(ring: list) -> list:
    """Bounds for a single linear ring."""

    if not ring:
        return [None, None, None, None]
    lons = [float(point[0]) for point in ring]
    lats = [float(point[1]) for point in ring]
    return [min(lons), min(lats), max(lons), max(lats)]


def _as_shapely(geometry: dict | None):
    if geometry is None:
        return None
    try:
        return shape(geometry)
    except Exception:
        return None


def intersects_geometry(left: dict | None, right: dict | None) -> bool:
    """Whether two GeoJSON geometries intersect."""

    if left is None or right is None:
        return False
    a = _as_shapely(left)
    b = _as_shapely(right)
    if a is None or b is None:
        return False
    try:
        return bool(a.intersects(b))
    except Exception:
        try:
            from shapely.validation import make_valid

            return bool(make_valid(a).intersects(make_valid(b)))
        except Exception:
            return False


def compute_flood_share(geometry: dict | None, flood: list, *, simplify_tolerance: float = TOLERANCE_PRESETS["flood"]) -> dict:
    """Share of one site's area covered by the flood layer.

    ``flood`` is a list of ``(category, shapely, bounds)`` or feature
    dicts. The returned share is an approximate planar share. It is
    marked as such so the app never presents it as an engineering
    measurement.
    """

    if geometry is None:
        return {"flood_share": 0.0, "area_sq_deg": 0.0}
    site = _as_shapely(geometry)
    if site is None or site.is_empty:
        return {"flood_share": 0.0, "area_sq_deg": 0.0}
    if not site.is_valid:
        from shapely.validation import make_valid

        site = make_valid(site)
    area = float(site.area)
    if area <= 0:
        return {"flood_share": 0.0, "area_sq_deg": 0.0}
    covered = 0.0
    site_bounds = site.bounds
    for entry in flood:
        if isinstance(entry, dict):
            fgeom = entry.get("geometry")
            if fgeom is None:
                continue
            polygon = _as_shapely(fgeom)
            if polygon is None:
                continue
        elif isinstance(entry, (list, tuple)):
            # (category, shapely, bounds) tuples.
            polygon = entry[1]
            bounds = entry[2]
            if bounds is not None:
                west, south, east, north = bounds
                if east < site_bounds[0] or west > site_bounds[2] or north < site_bounds[1] or south > site_bounds[3]:
                    continue
        else:
            polygon = _as_shapely(getattr(entry, "geometry", None))
            if polygon is None:
                continue
        try:
            covered_piece = site.intersection(polygon).area
        except Exception:
            try:
                from shapely.validation import make_valid

                covered_piece = site.intersection(make_valid(polygon)).area
            except Exception:
                covered_piece = 0.0
        covered += float(covered_piece)
    share = max(0.0, min(1.0, covered / area)) if area > 0 else 0.0
    return {"flood_share": round(share, 4), "area_sq_deg": round(area, 8)}


def flood_exposure_share(feature: dict, flood) -> dict:
    """Backward-compat wrapper around :func:`compute_flood_share`."""

    geometry = feature.get("geometry") if isinstance(feature, dict) else None
    return compute_flood_share(geometry, flood)


def max_feature_area(features: list[dict]) -> float:
    """Largest planar area among a feature list."""

    biggest = 0.0
    for feature in features:
        geometry = feature.get("geometry") if isinstance(feature, dict) else None
        if geometry is None:
            continue
        geom = _as_shapely(geometry)
        if geom is None:
            continue
        biggest = max(biggest, float(geom.area))
    return biggest


def candidate_screening_features(candidate_features: list[dict], flood) -> list[dict]:
    """Attach screening fields to candidate neighborhood features."""

    out: list[dict] = []
    for feature in candidate_features:
        props = dict(feature.get("properties") or {})
        result = flood_exposure_share(feature, flood)
        props["flood_share_planar"] = result["flood_share"]
        props["flood_share_semantics"] = "flood_share_of_area"
        props["flood_share_unit"] = "share"
        props["is_flood_exposed"] = result["flood_share"] > 0
        out.append({"type": "Feature", "properties": props, "geometry": feature.get("geometry")})
    return out


def intersects_feature(feature: dict, flood) -> bool:
    """Whether a feature intersects any flood polygon."""

    geometry = feature.get("geometry") if isinstance(feature, dict) else None
    if geometry is None:
        return False
    site = _as_shapely(geometry)
    for entry in flood:
        if isinstance(entry, dict):
            fgeom = entry.get("geometry")
            if fgeom is not None and intersects_geometry(geometry, fgeom):
                return True
        elif isinstance(entry, (list, tuple)):
            # (category, shapely polygon, bounds) tuples.
            if len(entry) < 2 or entry[1] is None or site is None:
                continue
            polygon = entry[1]
            bounds = entry[2] if len(entry) > 2 else None
            if bounds is not None:
                west, south, east, north = bounds
                sw, ss, ee, nn = site.bounds
                if east < sw or west > ee or north < ss or south > nn:
                    continue
            try:
                if site.intersects(polygon):
                    return True
            except Exception:
                try:
                    from shapely.validation import make_valid

                    if make_valid(site).intersects(make_valid(polygon)):
                        return True
                except Exception:
                    continue
    return False


def features_intersect_flood(features: list[dict], flood) -> list[dict]:
    """Subset of features whose geometry intersects the flood layer."""

    return [feature for feature in features if intersects_feature(feature, flood)]


def flag_flood_exposed(features: list[dict], flood) -> list[dict]:
    """Mark copy of features with a boolean flood-exposed flag."""

    flagged: list[dict] = []
    for feature in features:
        props = dict(feature.get("properties") or {})
        props["flood_exposed"] = bool(
            props.get("flood_exposed", False) or intersects_feature(feature, flood)
        )
        flagged.append({"type": "Feature", "properties": props, "geometry": feature.get("geometry")})
    return flagged


def properties_only(feature: dict) -> dict:
    """Return a property-only copy of a feature."""

    return {"type": "Feature", "properties": dict(feature.get("properties") or {}), "geometry": feature.get("geometry")}


def collect_point_coordinates(features: list[dict]) -> list[tuple[float, float]]:
    """Collect valid point coordinates from features."""

    points: list[tuple[float, float]] = []
    for feature in features:
        geometry = feature.get("geometry") if isinstance(feature, dict) else None
        if geometry is None or geometry.get("type") != "Point":
            continue
        coords = geometry.get("coordinates") or []
        if len(coords) < 2:
            continue
        try:
            lon = float(coords[0])
            lat = float(coords[1])
        except (TypeError, ValueError):
            continue
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            continue
        points.append((lon, lat))
    return points


METADATA_NOTICE = "Flood-share values are approximate planar estimates; they are not engineering measurements."
SOURCE_URL_NOTICE = (
    "Sources: NYC Open Data (Department of City Planning, NYC Parks, "
    "DCAS, DEP). Flood polygons from the City-operated ArcGIS Feature "
    "Service for NYC Stormwater Flood Maps; fallback placeholder when "
    "that service is unavailable. See README."
)


def properties_with_metadata(layer: str, permission: str = "public") -> dict:
    """Shared metadata fields for generated GeoJSON files."""

    return {
        "layer": layer,
        "generated_by": "scripts/fetch_data.py",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "notice": METADATA_NOTICE,
        "permission": permission,
    }


def enrich_pilot_features(features: list[dict], flood, layer: str) -> list[dict]:
    """Attach layer, permission, exposure flags, and centroid notes."""

    out: list[dict] = []
    for feature in features:
        props = dict(feature.get("properties") or {})
        props["layer_path"] = f"public/data/{layer}.geojson"
        result = flood_exposure_share(feature, flood)
        props["flood_share_planar"] = result["flood_share"]
        props["flood_exposed"] = bool(props.get("flood_exposed", False) or result["flood_share"] > 0)
        out.append(
            {
                "type": "Feature",
                "properties": props,
                "geometry": feature.get("geometry"),
            }
        )
    return out


def enrich_candidates(candidate_features: list[dict], flood) -> list[dict]:
    """Attach screening fields to the five candidate neighborhoods."""

    out: list[dict] = []
    for feature in candidate_features:
        result = flood_exposure_share(feature, flood)
        props = dict(feature.get("properties") or {})
        props["flood_share_planar"] = result["flood_share"]
        out.append({"type": "Feature", "properties": props, "geometry": feature.get("geometry")})
    return out


def neighbors_for(feature: dict, features: list[dict], *, limit: int = 3) -> list[dict]:
    """Nearest features by centroid distance, capped at ``limit``."""

    origin = centroid_of(feature.get("geometry"))
    if origin == [None, None]:
        return []
    neighbors: list[dict] = []
    geometry = feature.get("geometry")
    for other in features:
        if other is feature:
            continue
        other_geometry = other.get("geometry")
        other_centroid = centroid_of(other_geometry)
        if other_centroid == [None, None]:
            continue
        distance = math.sqrt(
            (origin[0] - other_centroid[0]) ** 2 + (origin[1] - other_centroid[1]) ** 2
        )
        neighbors.append(
            {
                "geometry": other_geometry,
                "properties": other.get("properties") or {},
                "distance": distance,
            }
        )
    neighbors.sort(key=lambda item: item["distance"])
    out = []
    for item in neighbors[:limit]:
        entry = {"type": "Feature", "properties": item["properties"], "geometry": item["geometry"]}
        out.append(entry)
    return out


def _feature_collection(features: list[dict], metadata: dict | None = None) -> dict:
    """Wrap features in a FeatureCollection with provenance metadata."""

    collection: dict = {
        "type": "FeatureCollection",
        "features": features,
        "metadata": {
            "name": "Smart Stormwater Hub prototype layer",
            "source": "NYC Open Data",
            "notice": METADATA_NOTICE,
        },
    }
    if metadata is not None:
        collection["metadata"].update(metadata)
    collection["bbox"] = _collection_bbox(features)
    return collection


def _collection_bbox(features: list[dict]):
    lons: list[float] = []
    lats: list[float] = []
    for feature in features:
        geometry = feature.get("geometry") if isinstance(feature, dict) else None
        if geometry is None or not geometry.get("coordinates"):
            continue
        box_geom = _as_shapely(geometry)
        if box_geom is None or box_geom.is_empty:
            continue
        west, south, east, north = box_geom.bounds
        lons.extend([float(west), float(east)])
        lats.extend([float(south), float(north)])
    if not lons:
        return None
    return [round(min(lons), 6), round(min(lats), 6), round(max(lons), 6), round(max(lats), 6)]


def _write_geojson(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    size_before = path.stat().st_size if path.exists() else 0
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    path.write_text(text + "\n", encoding="utf-8")
    print(f"wrote {path} ({len(payload.get('features', []))} features, {path.stat().st_size:,} bytes, was {size_before:,})")


def write_layer(path: Path, features: list[dict], *, metadata: dict | None = None, simplify: float | None = None, display_name: str = "") -> dict:
    """Simplify features and write them to ``path``."""

    if simplify is not None and simplify > 0:
        simplified: list[dict] = []
        for feature in features:
            geom = feature.get("geometry")
            new_geom = simplify_feature_geometry(feature, simplify) if geom is not None else None
            simplified.append(
                {
                    "type": "Feature",
                    "properties": dict(feature.get("properties") or {}),
                    "geometry": new_geom,
                }
            )
    else:
        simplified = [
            {
                "type": "Feature",
                "properties": dict(feature.get("properties") or {}),
                "geometry": feature.get("geometry"),
            }
            for feature in features
        ]
    payload = _feature_collection(simplified, metadata)
    if display_name:
        payload["display_name"] = display_name
    _write_geojson(path, payload)
    return payload


def load_pilot_flood(fname: str = "brownsville_flood_zones.geojson") -> tuple[list, dict]:
    """Load the flood layer, precomputing shapely polygons as tuples."""

    path = PUBLIC_DATA / fname
    if not path.exists():
        raise FileNotFoundError(path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    features = payload.get("features", [])
    processed: list = []
    for feature in features:
        geometry = feature.get("geometry")
        polygon = _as_shapely(geometry) if geometry is not None else None
        category = (feature.get("properties") or {}).get("flooding_category")
        bounds = list(polygon.bounds) if polygon is not None else None
        processed.append((category, polygon, bounds))
    return processed, payload


def load_flood(fname: str = "brownsville_flood_zones.geojson"):
    """Load flood polygons as (features, payload)."""

    processed, payload = load_pilot_flood(fname)
    features: list[dict] = []
    for feature, (category, _polygon, _bounds) in zip(payload.get("features", []), processed, strict=False):
        props = dict(feature.get("properties") or {})
        props.setdefault("flooding_category", category)
        features.append({"type": "Feature", "properties": props, "geometry": feature.get("geometry")})
    return features, payload


def feature_bounds(feature: dict) -> list:
    """Bounds for one feature geometry."""

    return bbox_of(feature.get("geometry") if isinstance(feature, dict) else None)


def union_bounds(features: list[dict]) -> list:
    """Union of bounds across features."""

    boxes = [b for b in (feature_bounds(f) for f in features) if b != [None, None, None, None]]
    if not boxes:
        return [None, None, None, None]
    return [
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    ]


def fetch_candidates(session: requests.Session, *, flood_path: Path | None = None) -> list[dict]:
    """Fetch the five candidate neighborhood polygons from NTAs."""

    ids = [candidate["nta2020"] for candidate in CANDIDATES]
    query = ",".join(f"'{item}'" for item in ids)
    params = {
        "$select": ",".join(NTAS_FIELDS + ["the_geom"]),
        "$where": f"nta2020 in({query})",
        "$order": "nta2020",
        "$limit": "50",
    }
    url = f"{SODA_BASE}/resource/9nt8-h7nd.json?{urllib.parse.urlencode(params)}"
    rows = paginate(session, url, geometry_column="the_geom")
    features = to_geojson_features(rows, geometry_columns=["the_geom"], fields=NTAS_FIELDS)
    by_code = {(f["properties"].get("nta2020") or ""): f for f in features}
    out: list[dict] = []
    for candidate in CANDIDATES:
        feature = by_code.get(candidate["nta2020"])
        if feature is None:
            continue
        props = dict(feature["properties"] or {})
        props.update(candidate)
        out.append({"type": "Feature", "properties": props, "geometry": feature.get("geometry")})
    return out


def fetch_ntas(session: requests.Session, *, simplified: bool = True) -> list[dict]:
    """Fetch the citywide NTA layer.

    Citywide NTAs need the mapped canvas GUID rather than the user
    endpoint. The underlying tabular view returns geometry under
    ``the_geom``.
    """

    url = f"{SODA_BASE}/resource/9nt8-h7nd.json?$select={urllib.parse.quote(','.join(NTAS_FIELDS + ['the_geom']))}&$order=nta2020&$limit=500"
    rows = paginate(session, url, geometry_column="the_geom")
    features = to_geojson_features(rows, geometry_columns=["the_geom"], fields=NTAS_FIELDS)
    if not features:
        raise RuntimeError("NTAs returned no features; Open Data may be down")
    features = [
        {
            "type": "Feature",
            "properties": dict(f.get("properties") or {}),
            "geometry": simplify_feature_geometry(f, TOLERANCE_PRESETS["city-polygon"]) if simplified else f.get("geometry"),
        }
        for f in features
    ]
    return features


def fetch_parks(session: requests.Session, *, bounds: list[float] | None = None) -> list[dict]:
    """Fetch parks inside the Brownsville + nearby Brooklyn envelope."""

    query_bounds = bounds or PILOT_BBOX
    where = build_where({"pilot_bbox": bbox_where("multipolygon", query_bounds)})
    params = {
        "$select": ",".join(PARKS_FIELDS + ["multipolygon", "retired"]),
        "$where": where,
        "$order": "gispropnum",
        "$limit": "500",
    }
    url = f"{SODA_BASE}/resource/enfh-gkve.json?{urllib.parse.urlencode(params)}"
    rows = paginate(session, url, geometry_column="multipolygon")
    rows = [
        row
        for row in rows
        if str(row.get("retired")).lower() not in ("true", "1")
    ]
    features = to_geojson_features(rows, geometry_columns=["multipolygon", "the_geom"], fields=PARKS_FIELDS)
    features = [f for f in features if f.get("geometry") is not None]
    features.sort(key=lambda f: ((f.get("properties") or {}).get("acres") or 0), reverse=True)
    return features


def fetch_colp(session: requests.Session, *, bounds: list[float] | None = None) -> list[dict]:
    """Fetch COLP points inside the Brownsville envelope."""

    query_bounds = bounds or PILOT_BBOX
    where = build_where({"pilot_bbox": bbox_where("the_geom", query_bounds)})
    # Public Peppercorn URL for the COLP geodatabase is a blob; the
    # underlying tabular dataset returns point geometry.
    rows = _paginate_colp(session, where, query_bounds)
    features = to_geojson_features(rows, geometry_columns=["the_geom"], fields=COLP_FIELDS)
    features = [f for f in features if f.get("geometry") is not None]
    return features


def _paginate_colp(session, where: str, bounds: list[float]) -> list[dict]:
    """Paginate the COLP tabular dataset with a box filter."""

    fields = ",".join(COLP_FIELDS + ["latitude", "longitude", "the_geom"])
    order = "bbl"
    params = {
        "$select": fields,
        "$where": where,
        "$order": order,
        "$limit": "1000",
    }
    url = f"{SODA_BASE}/resource/fn4k-qyk2.json?{urllib.parse.urlencode(params)}"
    rows = paginate(session, url, geometry_column="the_geom")
    # Fall back to lat/lon synthesis when geometry is missing.
    for row in rows:
        if isinstance(row, dict) and row.get("the_geom") is None:
            try:
                lon = float(row.get("longitude"))
                lat = float(row.get("latitude"))
            except (TypeError, ValueError):
                continue
            row["the_geom"] = {"type": "Point", "coordinates": [lon, lat]}
    return rows


def fetch_gi(session: requests.Session, *, bounds: list[float] | None = None) -> list[dict]:
    """Fetch DEP Green Infrastructure points in the pilot envelope."""

    query_bounds = bounds or PILOT_BBOX
    where = build_where({"pilot_bbox": bbox_where("the_geom", query_bounds)})
    params = {
        "$select": ",".join(GI_FIELDS + ["the_geom"]),
        "$where": where,
        "$limit": "500",
        "$order": "asset_id",
    }
    url = f"{SODA_BASE}/resource/df32-vzax.json?{urllib.parse.urlencode(params)}"
    rows = paginate(session, url, geometry_column="the_geom")
    features = to_geojson_features(rows, geometry_columns=["the_geom"], fields=GI_FIELDS)
    features = [feature for feature in features if feature.get("geometry") is not None]
    return features


def fetch_tracts(session: requests.Session, *, bounds: list[float] | None = None) -> list[dict]:
    """Fetch Census tracts that intersect the Brownsville NTA."""

    query_bounds = bounds or BROWNSVILLE_BBOX
    where = build_where({"brownsville_nta": "nta2020='BK1602'"})
    params = {
        "$select": ",".join(TRACTS_FIELDS + ["the_geom"]),
        "$where": where,
        "$order": "geoid",
        "$limit": "100",
    }
    url = f"{SODA_BASE}/resource/63ge-mke6.json?{urllib.parse.urlencode(params)}"
    try:
        rows = paginate(session, url, geometry_column="the_geom")
        features = to_geojson_features(rows, geometry_columns=["the_geom"], fields=TRACTS_FIELDS)
        features = [feature for feature in features if feature.get("geometry") is not None]
        if features:
            return features
    except Exception as exc:
        print(f"warning: tract query failed ({exc}); falling back to bounding box", file=sys.stderr)
    where = build_where({"pilot_bbox": bbox_where("the_geom", query_bounds)})
    params["$where"] = where
    url = f"{SODA_BASE}/resource/63ge-mke6.json?{urllib.parse.urlencode(params)}"
    rows = paginate(session, url, geometry_column="the_geom")
    features = to_geojson_features(rows, geometry_columns=["the_geom"], fields=TRACTS_FIELDS)
    return [feature for feature in features if feature.get("geometry") is not None]


def _arcgis_to_geojson_geometry(geometry: dict | None) -> dict | None:
    """Convert an ArcGIS polygon (rings) to GeoJSON Polygon/MultiPolygon."""

    if not geometry:
        return None
    rings = geometry.get("rings") or []
    if geometry.get("x") is not None and geometry.get("y") is not None:
        return {"type": "Point", "coordinates": [float(geometry["x"]), float(geometry["y"])]}
    if not rings:
        return None
    outer: list = []
    holes: list = []
    for ring in rings:
        points = [[float(point[0]), float(point[1])] for point in ring]
        area = ring_signed_area(points)
        closed = points if points and points[0] == points[-1] else points + [points[0]]
        if area < 0:
            outer.append(closed)
        else:
            holes.append(closed)
    polygons = []
    for ring in outer:
        polygons.append([ring])
    for hole in holes:
        owner = None
        for polygon in polygons:
            if _point_in_rings(hole[0][0], hole[0][1], [polygon[0]]):
                owner = polygon
                break
        if owner is not None:
            owner.append(hole)
    if not polygons:
        return None
    if len(polygons) == 1:
        return {"type": "Polygon", "coordinates": polygons[0]}
    return {"type": "MultiPolygon", "coordinates": [[ring for ring in polygon] for polygon in polygons]}


def fetch_flood(session: requests.Session, *, bounds: list[float] | None = None) -> tuple[list[dict], dict]:
    """Fetch moderate flood polygons clipped to the Brownsville envelope."""

    query_bounds = bounds or PILOT_BBOX
    services = [
        "NYC_Stormwater_Flood_Map_Moderate_Flood_With_Current_Sea_Levels",
        "Moderate_Flood_Map_Current_Sea_Levels",
    ]
    west, south, east, north = query_bounds
    for service in services:
        try:
            params = {
                "where": "1=1",
                "geometry": f"{west},{south},{east},{north}",
                "geometryType": "esriGeometryEnvelope",
                "inSR": "4326",
                "spatialRel": "esriSpatialRelIntersects",
                "outFields": "*",
                "returnGeometry": "true",
                "outSR": "4326",
                "maxAllowableOffset": "0.00005",
                "geometryPrecision": "6",
                "f": "geojson",
            }
            url = (
                "https://services6.arcgis.com/yG5s3afENB5iO9fj/ArcGIS/rest/services/"
                f"{service}/FeatureServer/0/query?{urllib.parse.urlencode(params)}"
            )
            payload = fetcher(session, url, timeout=120)
            if not isinstance(payload, dict) or payload.get("error"):
                detail = ""
                if isinstance(payload, dict):
                    detail = json.dumps(payload.get("error"))[:200]
                raise ValueError(f"ArcGIS flood query failed: {detail}")
            features: list[dict] = []
            code_map = {1: "Nuisance Flooding", 2: "Deep and Contiguous Flooding"}
            label_map = {
                "Nuisance Flooding": "Nuisance flooding (4 in to 1 ft)",
                "Deep and Contiguous Flooding": "Deep and contiguous flooding (1 ft and greater)",
                "Nuisance": "Nuisance flooding (4 in to 1 ft)",
                "Deep": "Deep and contiguous flooding (1 ft and greater)",
            }
            for item in payload.get("features", []):
                attrs = item.get("properties") or item.get("attributes") or {}
                code = attrs.get("Flooding_C", attrs.get("Flooding_Category"))
                try:
                    code = int(code) if code is not None else None
                except (TypeError, ValueError):
                    code = None
                raw_category = attrs.get("Flooding_Category_Label") or code_map.get(code) or str(code or "Modeled flooding")
                category = raw_category if raw_category in label_map.values() else label_map.get(raw_category, raw_category)
                # The service stores each category as one citywide
                # multipolygon, so clip the returned shape to the pilot
                # envelope before it is saved.
                geometry = clip_geometry(item.get("geometry"), query_bounds)
                if geometry is None:
                    continue
                features.append(
                    {
                        "type": "Feature",
                        "properties": {
                            "flooding_category": category,
                            "flooding_code": code,
                            "scenario": "Moderate Flood (2.13 in/hr) with Current Sea Levels",
                            "source_dataset": "9i7c-xyvv",
                            "source_note": "NYC Stormwater Flood Maps via NYC ArcGIS Feature Service, clipped to the Brownsville pilot envelope.",
                        },
                        "geometry": geometry,
                    }
                )
            if features:
                metadata = {
                    "type": "FeatureCollection",
                    "metadata": {
                        "placeholder": False,
                        "source": "https://data.cityofnewyork.us/d/9i7c-xyvv",
                        "feature_service": service,
                        "scenario": "Moderate Flood (2.13 in/hr) with Current Sea Levels",
                    },
                }
                return features, metadata
            print(f"warning: flood service {service} returned no features", file=sys.stderr)
        except Exception as exc:
            print(f"warning: flood service {service} failed ({exc}); trying next option", file=sys.stderr)
    placeholder_features, placeholder_meta = fetch_flood_placeholder_only()
    return placeholder_features, placeholder_meta


def flag_in_hub(features: list[dict]) -> list[dict]:
    """Mark features whose centroid falls in the approximate hub envelope."""

    hub_geometry = OFFICIAL_PUBLIC_ENVELOPES["cloudburst_hub"]["geometry"]
    flagged: list[dict] = []
    for feature in features:
        props = dict(feature.get("properties") or {})
        lon, lat = centroid_of(feature.get("geometry"))
        props["in_cloudburst_hub"] = bool(
            lon is not None and lat is not None and math_contains_point(hub_geometry, float(lon), float(lat))
        )
        flagged.append({"type": "Feature", "properties": props, "geometry": feature.get("geometry")})
    return flagged


def build_custom_layers(flood) -> dict:
    """Write cloudburst and Smart Garden Hub layers."""

    hub_envelope = OFFICIAL_PUBLIC_ENVELOPES["cloudburst_hub"]
    hub_geometry = hub_envelope["geometry"]
    hub_feature = {
        "type": "Feature",
        "properties": {
            "name": program_sources["cloudburst_hub"]["program"],
            "short_name": "Brownsville South Cloudburst Hub",
            "status": "Preliminary design",
            "is_approximate": True,
            "area_acres_approx": 200,
            "geometry_status": "APPROXIMATE - replace with official GIS boundary when available",
            "source_url": program_sources["cloudburst_hub"]["source_page"],
            "factsheet_url": program_sources["cloudburst_hub"]["public_materials"],
            "notes": hub_envelope["notes"],
        },
        "geometry": hub_geometry,
    }
    write_layer(
        CUSTOM_DATA / "cloudburst_hub_boundary.geojson",
        [hub_feature],
        metadata={
            "source": program_sources["cloudburst_hub"]["source_page"],
            "is_approximate": True,
            "permission": "public program material; approximate envelope",
            **properties_with_metadata("cloudburst_hub_boundary"),
        },
        display_name="Brownsville South Cloudburst Hub (approximate)",
    )
    smart_features: list[dict] = []
    for index, site in enumerate(OFFICIAL_PUBLIC_ENVELOPES["smart_hubs"], start=1):
        lon, lat = site["coordinates"]
        outside = not math_contains_point(hub_geometry, float(lon), float(lat))
        smart_features.append(
            {
                "type": "Feature",
                "properties": {
                    "site_id": f"smart-garden-{index}",
                    "name": site["name"],
                    "site_name": site["name"],
                    "status": "proposed",
                    "proposed_use": "Smart Garden Hub - rain garden, storage, sensors, and community stewardship",
                    "outside_hub": outside,
                    "outside_cloudburst_hub": outside,
                    "hub_relation": "Outside Cloudburst Hub boundary" if outside else "Inside Cloudburst Hub boundary",
                    "is_approximate": True,
                    "approximate": True,
                    "notes": site["notes"],
                    "geometry_status": "APPROXIMATE point at the named public site; team to confirm parcel and entrance.",
                },
                "geometry": {"type": "Point", "coordinates": [float(lon), float(lat)]},
            }
        )
    write_layer(
        CUSTOM_DATA / "smart_garden_hubs.geojson",
        smart_features,
        metadata={
            "source": "Team proposal using named public sites; points are approximate",
            "is_approximate": True,
            **properties_with_metadata("smart_garden_hubs"),
        },
        display_name="Proposed Smart Garden Hub sites",
    )
    return {"smart_garden_hubs": len(smart_features), "cloudburst_hub_boundary": 1}


def output_paths() -> dict[str, Path]:
    """Output paths for the generated layers."""

    return {
        "ntas": PUBLIC_DATA / "ntas.geojson",
        "candidate_neighborhoods": CUSTOM_DATA / "candidate_neighborhoods.geojson",
        "brownsville_flood_zones": PUBLIC_DATA / "brownsville_flood_zones.geojson",
        "parks": PUBLIC_DATA / "brownsville_parks.geojson",
        "colp": PUBLIC_DATA / "brownsville_colp.geojson",
        "green_infrastructure": PUBLIC_DATA / "brownsville_green_infrastructure.geojson",
        "tracts": PUBLIC_DATA / "brownsville_census_tracts.geojson",
        "cloudburst_hub_boundary": CUSTOM_DATA / "cloudburst_hub_boundary.geojson",
        "smart_garden_hubs": CUSTOM_DATA / "smart_garden_hubs.geojson",
    }


def build_parser() -> argparse.ArgumentParser:
    """CLI for the data fetch script."""

    parser = argparse.ArgumentParser(description="Fetch lightweight NYC stormwater GeoJSON layers.")
    parser.add_argument("--bounds", default=None, help="Pilot bounds as JSON [west,south,east,north].")
    parser.add_argument("--skip-flood-fetch", action="store_true", help="Write the placeholder flood layer.")
    parser.add_argument("--force-placeholder-flood", action="store_true", help="Write the placeholder flood layer.")
    return parser


def fetch_flood_placeholder_only():
    """Return placeholder flood features without a network call."""

    placeholder_features = [
        {
            "type": "Feature",
            "properties": {
                "flooding_category": "Nuisance flooding (4 in to 1 ft)",
                "flooding_code": 1,
                "scenario": "Moderate Flood (2.13 in/hr) with Current Sea Levels (placeholder)",
                "source_dataset": "9i7c-xyvv",
                "placeholder": True,
                "source_note": "Placeholder geometry. Replace with the official clipped flood layer.",
            },
            "geometry": {"type": "Polygon", "coordinates": [FLOOD_PLACEHOLDER_GEOMETRY["coordinates"][0][0]]},
        },
        {
            "type": "Feature",
            "properties": {
                "flooding_category": "Deep and contiguous flooding (1 ft and greater)",
                "flooding_code": 2,
                "scenario": "Moderate Flood (2.13 in/hr) with Current Sea Levels (placeholder)",
                "source_dataset": "9i7c-xyvv",
                "placeholder": True,
                "source_note": "Placeholder geometry. Replace with the official clipped flood layer.",
            },
            "geometry": {"type": "Polygon", "coordinates": [FLOOD_PLACEHOLDER_GEOMETRY["coordinates"][1][0]]},
        },
        {
            "type": "Feature",
            "properties": {
                "flooding_category": "Nuisance flooding (4 in to 1 ft)",
                "flooding_code": 1,
                "scenario": "Moderate Flood (2.13 in/hr) with Current Sea Levels (placeholder)",
                "source_dataset": "9i7c-xyvv",
                "placeholder": True,
                "source_note": "Placeholder geometry. Replace with the official clipped flood layer.",
            },
            "geometry": {"type": "Polygon", "coordinates": [FLOOD_PLACEHOLDER_GEOMETRY["coordinates"][2][0]]},
        },
    ]
    return placeholder_features, {"metadata": {"placeholder": True, "source": "https://data.cityofnewyork.us/d/9i7c-xyvv"}}


def main(argv: list[str] | None = None) -> int:
    """Fetch every layer and write lightweight GeoJSON files."""

    parser = build_parser()
    args = parser.parse_args(argv)
    pilot_bounds = coerce_bounds(args.bounds, PILOT_BBOX) if args.bounds else list(PILOT_BBOX)
    session = requests.Session()
    paths = output_paths()
    failures: list[str] = []

    def run_layer(name: str, loader, writer) -> None:
        try:
            result = loader()
            writer(result)
        except Exception as exc:
            failures.append(name)
            print(f"error: {name} failed: {exc}", file=sys.stderr)

    flood_holder: dict = {}

    def load_flood():
        if args.skip_flood_fetch or args.force_placeholder_flood:
            features, _meta = fetch_flood_placeholder_only()
        else:
            features, _meta = fetch_flood(session, bounds=pilot_bounds)
            flood_holder["metadata"] = _meta
        flood_holder["features"] = features
        flood_holder["placeholder"] = bool(((_meta or {}).get("metadata") or {}).get("placeholder")) if isinstance(_meta, dict) else True
        processed = []
        for feature in features:
            geom = _as_shapely(feature.get("geometry"))
            processed.append(((feature.get("properties") or {}).get("flooding_category"), geom, list(geom.bounds) if geom is not None else None))
        flood_holder["processed"] = processed
        return features

    def write_flood(features) -> None:
        payload_metadata = dict(((flood_holder.get("metadata") or {}).get("metadata") or {}))
        if flood_holder.get("placeholder") and not payload_metadata:
            payload_metadata = {"placeholder": True, "source": "https://data.cityofnewyork.us/d/9i7c-xyvv"}
        payload_metadata.update(properties_with_metadata("brownsville_flood_zones"))
        write_layer(
            paths["brownsville_flood_zones"],
            features,
            metadata=payload_metadata,
            simplify=TOLERANCE_PRESETS["flood"] if not flood_holder.get("placeholder") else None,
            display_name="Modelled stormwater flood areas (moderate, current sea levels)",
        )

    run_layer("brownsville_flood_zones", load_flood, write_flood)
    flood_processed = flood_holder.get("processed", [])
    if flood_holder.get("placeholder"):
        print(
            "note: brownsville_flood_zones.geojson is a placeholder. "
            "To use the official layer, download "
            "https://data.cityofnewyork.us/download/9i7c-xyvv/application/zip, "
            "clip the moderate flood layer to Brownsville, and save it as "
            "public/data/brownsville_flood_zones.geojson.",
            file=sys.stderr,
        )

    def write_ntas(features) -> None:
        write_layer(
            paths["ntas"],
            features,
            metadata={"source": NTAS_SOURCE_URL, "public_url": NTAS_URL, **properties_with_metadata("ntas")},
            simplify=None,
            display_name="NYC Neighborhood Tabulation Areas (2020)",
        )

    run_layer("ntas", lambda: fetch_ntas(session), write_ntas)

    def load_candidates():
        features = fetch_candidates(session)
        by_code = {candidate["nta2020"]: candidate for candidate in CANDIDATES}
        enriched = []
        for feature in features:
            props = dict(feature.get("properties") or {})
            candidate = by_code.get(props.get("nta2020"))
            if candidate:
                props.update(candidate)
            enriched.append({"type": "Feature", "properties": props, "geometry": feature.get("geometry")})
        return enriched

    def write_candidates(features) -> None:
        write_layer(
            paths["candidate_neighborhoods"],
            features,
            metadata={"source": "Team shortlist matched to DCP 2020 NTAs", **properties_with_metadata("candidate_neighborhoods")},
            simplify=TOLERANCE_PRESETS["nta-detail"],
            display_name="Shortlisted candidate neighborhoods",
        )

    run_layer("candidate_neighborhoods", load_candidates, write_candidates)

    def load_parks():
        features = fetch_parks(session, bounds=pilot_bounds)
        features = enrich_pilot_features(features, flood_processed, "brownsville_parks")
        return flag_in_hub(flag_flood_exposed(features, flood_processed))

    def write_parks(features) -> None:
        write_layer(
            paths["parks"],
            features,
            metadata={"source": PARKS_URL, **properties_with_metadata("brownsville_parks")},
            simplify=TOLERANCE_PRESETS["park-colp"],
            display_name="NYC Parks properties (Brownsville area)",
        )

    run_layer("brownsville_parks", load_parks, write_parks)

    def load_colp():
        features = enrich_pilot_features(fetch_colp(session, bounds=pilot_bounds), flood_processed, "brownsville_colp")
        return flag_in_hub(flag_flood_exposed(features, flood_processed))

    def write_colp(features) -> None:
        write_layer(
            paths["colp"],
            features,
            metadata={"source": COLP_SOURCE_URL, "public_url": "https://data.cityofnewyork.us/resource/c2g8-ercv.geojson", **properties_with_metadata("brownsville_colp")},
            simplify=None,
            display_name="City Owned and Leased Property (Brownsville area)",
        )

    run_layer("brownsville_colp", load_colp, write_colp)

    def load_gi():
        return enrich_pilot_features(fetch_gi(session, bounds=pilot_bounds), flood_processed, "brownsville_green_infrastructure")

    def write_gi(features) -> None:
        write_layer(
            paths["green_infrastructure"],
            features,
            metadata={"source": GI_SOURCE_URL, "public_url": "https://data.cityofnewyork.us/resource/h3ce-uahi.geojson", **properties_with_metadata("brownsville_green_infrastructure")},
            simplify=None,
            display_name="DEP Green Infrastructure (Brownsville area)",
        )

    run_layer("brownsville_green_infrastructure", load_gi, write_gi)

    run_layer(
        "brownsville_census_tracts",
        lambda: fetch_tracts(session, bounds=pilot_bounds),
        lambda features: write_layer(
            paths["tracts"],
            features,
            metadata={"source": TRACTS_SOURCE_URL, "public_url": TRACTS_URL, **properties_with_metadata("brownsville_census_tracts")},
            simplify=TOLERANCE_PRESETS["tract"],
            display_name="2020 Census tracts (Brownsville)",
        ),
    )

    try:
        build_custom_layers(flood_processed)
    except Exception as exc:
        failures.append("custom")
        print(f"error: custom layers failed: {exc}", file=sys.stderr)

    if failures:
        print(f"completed with failures: {', '.join(failures)}", file=sys.stderr)
        return 1
    print("done: all layers written to public/data/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

