#!/usr/bin/env python3
"""Convert official ArcGIS Pro shapefiles in GIS_layers/ to WGS84 GeoJSON.

Reads the five team shapefiles, reprojects to EPSG:4326, and writes clean
FeatureCollections into public/data/custom/. Also builds the 7 final Smart
Hub candidate sites (4 community gardens + 1 open space + 2 vacant lots)
from the official COLP / hub-candidate layers so the map matches the team's
non-overlapping site accounting.

Brownsville_All_Hub_Candidates.shp currently contains the open-space polygon
only; the 4 gardens and 2 vacant lots are assembled from
ALL_COLP_BROWNSVILLE.shp / 3_FINAL_COLP.shp using the team's categorization.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import MultiPoint, mapping, shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
GIS_DIR = ROOT / "GIS_layers"
OUT_DIR = ROOT / "public" / "data" / "custom"
PARKS_PATH = ROOT / "public" / "data" / "brownsville_parks.geojson"

TARGET_CRS = "EPSG:4326"

SHAPEFILES = {
    "brownsville_boundary": GIS_DIR / "Brownsville_Boundary.shp",
    "cloudburst_hub_boundary": GIS_DIR / "South_Cloudburst_Boundary.shp",
    "hub_candidates_source": GIS_DIR / "Brownsville_All_Hub_Candidates.shp",
    "colp_all_flood_exposed": GIS_DIR / "ALL_COLP_BROWNSVILLE.shp",
    "colp_final_separate": GIS_DIR / "3_FINAL_COLP.shp",
}

# Prefer Parks property polygons when matching community gardens by name.
GARDEN_PARK_MATCHES = {
    "Amboy Neighborhood Center": "Amboy Neighborhood Center",
    "Isabahlia Community Garden": "Isabahlia Community Garden",
    "Brownsville Community Farm": "Brownsville Community Farm",
    "Fantasy Garden": "Fantasy Garden",
}


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def clean_value(value):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if hasattr(value, "isoformat"):
        try:
            return value.isoformat()
        except Exception:
            return str(value)
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            pass
    if pd.isna(value):
        return None
    return value


def round_coords(coords, digits=6):
    if isinstance(coords, (int, float)):
        return round(float(coords), digits)
    return [round_coords(item, digits) for item in coords]


def geometry_to_geojson(geom):
    if geom is None or geom.is_empty:
        return None
    mapped = mapping(geom)
    return {
        "type": mapped["type"],
        "coordinates": round_coords(mapped["coordinates"]),
    }


def gdf_to_features(gdf: gpd.GeoDataFrame, *, drop_cols: set[str] | None = None) -> list[dict]:
    drop_cols = drop_cols or set()
    features = []
    for _, row in gdf.iterrows():
        props = {}
        for key, value in row.items():
            if key == "geometry" or key in drop_cols:
                continue
            props[str(key)] = clean_value(value)
        features.append(
            {
                "type": "Feature",
                "properties": props,
                "geometry": geometry_to_geojson(row.geometry),
            }
        )
    return features


def write_geojson(path: Path, features: list[dict], metadata: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "type": "FeatureCollection",
        "features": features,
        "metadata": {
            "generated_by": "scripts/convert_shapefiles.py",
            "generated_at": now_iso(),
            "crs": TARGET_CRS,
            **metadata,
        },
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)} ({len(features)} features, {path.stat().st_size:,} bytes)")


def read_shapefile(path: Path) -> gpd.GeoDataFrame:
    if not path.exists():
        raise FileNotFoundError(path)
    gdf = gpd.read_file(path)
    if gdf.crs is None:
        raise ValueError(f"{path.name} has no CRS; cannot reproject safely")
    if str(gdf.crs).upper() not in {TARGET_CRS, "EPSG:4326", "WGS84"}:
        gdf = gdf.to_crs(TARGET_CRS)
    else:
        gdf = gdf.set_crs(TARGET_CRS, allow_override=True)
    return gdf


def point_in_hub(geom, hub_geom) -> bool:
    if geom is None or hub_geom is None or geom.is_empty:
        return False
    try:
        return bool(hub_geom.covers(geom) or hub_geom.intersects(geom))
    except Exception:
        return False


def space_type_from_usetype(usetype: str | None, typecatego: str | None = None) -> str:
    text = f"{usetype or ''} {typecatego or ''}".upper()
    if "GARDEN" in text:
        return "community_garden"
    if "VACANT" in text or "NO USE" in text:
        return "vacant_lot"
    if "PARK" in text or "OPEN SPACE" in text:
        return "open_space"
    return "other"


def space_type_label(space_type: str) -> str:
    return {
        "community_garden": "Community garden",
        "open_space": "Open space",
        "vacant_lot": "Vacant lot",
    }.get(space_type, "Other")


def load_park_lookup() -> dict[str, object]:
    if not PARKS_PATH.exists():
        return {}
    parks = gpd.read_file(PARKS_PATH)
    lookup = {}
    for _, row in parks.iterrows():
        for key in (row.get("signname"), row.get("name311")):
            if key:
                lookup[str(key).strip().lower()] = row.geometry
    return lookup


def build_hub_candidates(all_colp: gpd.GeoDataFrame, final_colp: gpd.GeoDataFrame, hub_source: gpd.GeoDataFrame, hub_geom) -> list[dict]:
    """Assemble the 7 final non-overlapping Smart Hub candidate sites."""

    park_lookup = load_park_lookup()
    features: list[dict] = []

    gardens = all_colp[all_colp["USETYPE"].astype(str).str.upper() == "COMMUNITY GARDEN"].copy()
    gardens["garden_name"] = gardens["signname"].fillna(gardens["PARCELNAME"]).astype(str).str.strip()

    for garden_name, group in gardens.groupby("garden_name", dropna=False):
        representative = group.iloc[0]
        match_name = GARDEN_PARK_MATCHES.get(garden_name, garden_name)
        park_geom = park_lookup.get(str(match_name).strip().lower())
        if park_geom is not None:
            geom = park_geom
            geometry_source = "NYC Parks Properties polygon matched by name"
        else:
            pts = [g for g in group.geometry if g is not None and not g.is_empty]
            geom = MultiPoint(pts).centroid if pts else representative.geometry
            geometry_source = "COLP point centroid for garden parcels"

        in_hub = point_in_hub(geom if geom.geom_type == "Point" else geom.representative_point(), hub_geom)
        # Also treat polygon intersection with hub as inside.
        if geom.geom_type != "Point":
            in_hub = point_in_hub(geom, hub_geom)

        bbls = sorted({str(clean_value(v)).replace(".0", "") for v in group["BBL"].tolist() if clean_value(v) is not None})
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "site_id": f"garden-{len([f for f in features if f['properties']['space_type']=='community_garden'])+1}",
                    "site_name": garden_name,
                    "name": garden_name,
                    "space_type": "community_garden",
                    "space_type_label": space_type_label("community_garden"),
                    "hub_type": "Smart Garden Hub",
                    "hub_status": "Final candidate",
                    "agency": clean_value(representative.get("AGENCY")),
                    "use_type": clean_value(representative.get("USETYPE")),
                    "parcel_name": clean_value(representative.get("PARCELNAME")),
                    "address": clean_value(representative.get("ADDRESS")),
                    "bbl_list": bbls,
                    "bbl": ", ".join(bbls) if bbls else None,
                    "colp_record_count": int(len(group)),
                    "outside_hub": not in_hub,
                    "outside_cloudburst_hub": not in_hub,
                    "in_cloudburst_hub": in_hub,
                    "hub_relation": "Outside Cloudburst Hub boundary" if not in_hub else "Inside Cloudburst Hub boundary",
                    "geometry_source": geometry_source,
                    "is_approximate": False,
                    "notes": (
                        f"{len(group)} flood-exposed COLP parcel record(s) roll up to this community garden "
                        "so gardens are not double-counted against the 3 separately analyzed COLP sites."
                    ),
                },
                "geometry": geometry_to_geojson(geom),
            }
        )

    # Open space from hub-candidates shapefile (preferred) or final COLP park.
    open_space_rows = hub_source.copy()
    if len(open_space_rows) == 0:
        open_space_rows = final_colp[final_colp["USETYPE"].astype(str).str.upper() == "PARK"].copy()

    for idx, row in open_space_rows.iterrows():
        geom = row.geometry
        in_hub = point_in_hub(geom if geom.geom_type == "Point" else geom, hub_geom)
        parcel = clean_value(row.get("PARCELNAME")) or clean_value(row.get("signname")) or clean_value(row.get("name311"))
        bbl = clean_value(row.get("BBL"))
        # Match the open-space parcel to the Parks / final COLP name when possible.
        if parcel and "WOODSON" in str(parcel).upper():
            site_name = "Carter G. Woodson Children's Park"
        elif bbl is not None and str(bbl).startswith("3037430035"):
            site_name = "Carter G. Woodson Children's Park"
        else:
            site_name = parcel or clean_value(row.get("address")) or clean_value(row.get("ADDRESS")) or "Open space hub candidate"
        if "WOODSON" in str(site_name).upper() and "Carter" not in str(site_name):
            site_name = "Carter G. Woodson Children's Park"
        # Fall back through final COLP park parcel name for this BBL.
        if site_name == clean_value(row.get("address")) or site_name == clean_value(row.get("ADDRESS")):
            match = final_colp[final_colp["BBL"].astype(str) == str(row.get("BBL"))]
            if len(match):
                final_parcel = clean_value(match.iloc[0].get("PARCELNAME"))
                if final_parcel:
                    site_name = (
                        "Carter G. Woodson Children's Park"
                        if "WOODSON" in str(final_parcel).upper()
                        else final_parcel.title()
                    )

        features.append(
            {
                "type": "Feature",
                "properties": {
                    "site_id": clean_value(row.get("Site_ID")) or "open-space-1",
                    "site_name": site_name,
                    "name": site_name,
                    "space_type": "open_space",
                    "space_type_label": space_type_label("open_space"),
                    "hub_type": clean_value(row.get("Hub_Type")) or "Smart Park Hub",
                    "hub_status": clean_value(row.get("Hub_Status")) or "Final candidate",
                    "hub_reason": clean_value(row.get("Hub_Reason")),
                    "flood_pct": clean_value(row.get("Flood_Pct")),
                    "agency": clean_value(row.get("AGENCY")) or clean_value(row.get("OwnerName")),
                    "use_type": clean_value(row.get("USETYPE")) or clean_value(row.get("typecatego")) or "Open Space",
                    "parcel_name": clean_value(row.get("PARCELNAME")) or site_name,
                    "address": clean_value(row.get("ADDRESS")) or clean_value(row.get("address")),
                    "bbl": clean_value(row.get("BBL")),
                    "outside_hub": not in_hub,
                    "outside_cloudburst_hub": not in_hub,
                    "in_cloudburst_hub": in_hub,
                    "hub_relation": "Outside Cloudburst Hub boundary" if not in_hub else "Inside Cloudburst Hub boundary",
                    "geometry_source": "Brownsville_All_Hub_Candidates.shp",
                    "is_approximate": False,
                    "notes": clean_value(row.get("Notes"))
                    or "Open-space Smart Hub candidate analyzed as one of the 3 separately counted COLP sites.",
                },
                "geometry": geometry_to_geojson(geom),
            }
        )

    vacant_rows = final_colp[final_colp["USETYPE"].astype(str).str.upper().str.contains("VACANT", na=False)].copy()
    for i, (_, row) in enumerate(vacant_rows.iterrows(), start=1):
        geom = row.geometry
        in_hub = point_in_hub(geom, hub_geom)
        address = clean_value(row.get("ADDRESS")) or f"Vacant lot {i}"
        site_name = f"Vacant lot — {address.title()}" if address else f"Vacant lot {i}"
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "site_id": f"vacant-{i}",
                    "site_name": site_name,
                    "name": site_name,
                    "space_type": "vacant_lot",
                    "space_type_label": space_type_label("vacant_lot"),
                    "hub_type": "Smart Vacant-Lot Hub",
                    "hub_status": "Final candidate",
                    "agency": clean_value(row.get("AGENCY")),
                    "use_type": clean_value(row.get("USETYPE")),
                    "parcel_name": clean_value(row.get("PARCELNAME")),
                    "address": address,
                    "bbl": clean_value(row.get("BBL")),
                    "outside_hub": not in_hub,
                    "outside_cloudburst_hub": not in_hub,
                    "in_cloudburst_hub": in_hub,
                    "hub_relation": "Outside Cloudburst Hub boundary" if not in_hub else "Inside Cloudburst Hub boundary",
                    "geometry_source": "3_FINAL_COLP.shp",
                    "is_approximate": False,
                    "notes": "One of the 3 separately analyzed COLP sites (vacant lot).",
                },
                "geometry": geometry_to_geojson(geom),
            }
        )

    return features


def enrich_colp(gdf: gpd.GeoDataFrame, hub_geom, *, subset: str) -> gpd.GeoDataFrame:
    rows = []
    for _, row in gdf.iterrows():
        props = row.copy()
        space_type = space_type_from_usetype(row.get("USETYPE"), row.get("typecatego"))
        in_hub = point_in_hub(row.geometry, hub_geom)
        props["space_type"] = space_type
        props["space_type_label"] = space_type_label(space_type)
        props["site_name"] = (
            clean_value(row.get("signname"))
            or clean_value(row.get("PARCELNAME"))
            or clean_value(row.get("ADDRESS"))
            or "COLP site"
        )
        props["flood_exposed"] = True
        props["in_cloudburst_hub"] = in_hub
        props["outside_hub"] = not in_hub
        props["colp_subset"] = subset
        props["is_approximate"] = False
        rows.append(props)
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=TARGET_CRS)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    boundary = read_shapefile(SHAPEFILES["brownsville_boundary"])
    hub = read_shapefile(SHAPEFILES["cloudburst_hub_boundary"])
    hub_source = read_shapefile(SHAPEFILES["hub_candidates_source"])
    all_colp = read_shapefile(SHAPEFILES["colp_all_flood_exposed"])
    final_colp = read_shapefile(SHAPEFILES["colp_final_separate"])

    hub_geom = unary_union(hub.geometry)

    # 1) Official Brownsville pilot boundary
    boundary_features = gdf_to_features(boundary)
    for feature in boundary_features:
        feature["properties"].update(
            {
                "name": feature["properties"].get("ntaname") or "Brownsville",
                "layer": "brownsville_boundary",
                "is_approximate": False,
                "is_official": True,
            }
        )
    write_geojson(
        OUT_DIR / "brownsville_boundary.geojson",
        boundary_features,
        {
            "source_shapefile": "GIS_layers/Brownsville_Boundary.shp",
            "layer": "brownsville_boundary",
            "is_approximate": False,
            "description": "Official Brownsville pilot boundary",
        },
    )

    # 2) Official South Cloudburst Hub boundary
    hub_features = gdf_to_features(hub)
    for feature in hub_features:
        feature["properties"].update(
            {
                "name": "Brownsville South Cloudburst Hub",
                "short_name": "Brownsville South Cloudburst Hub",
                "status": "Official traced project boundary",
                "is_approximate": False,
                "is_official": True,
                "geometry_status": "Official team-traced NYC DEP Brownsville South Cloudburst Hub boundary",
                "source_url": "https://www.nyc.gov/site/dep/environment/cloudburst.page",
                "layer": "cloudburst_hub_boundary",
            }
        )
    write_geojson(
        OUT_DIR / "cloudburst_hub_boundary.geojson",
        hub_features,
        {
            "source_shapefile": "GIS_layers/South_Cloudburst_Boundary.shp",
            "layer": "cloudburst_hub_boundary",
            "is_approximate": False,
            "description": "Official traced NYC DEP Brownsville South Cloudburst Hub project boundary",
        },
    )

    # 3) All 11 flood-exposed COLP records
    all_enriched = enrich_colp(all_colp, hub_geom, subset="all_flood_exposed")
    write_geojson(
        OUT_DIR / "colp_all_flood_exposed.geojson",
        gdf_to_features(all_enriched),
        {
            "source_shapefile": "GIS_layers/ALL_COLP_BROWNSVILLE.shp",
            "layer": "colp_all_flood_exposed",
            "count": len(all_enriched),
            "description": "All 11 flood-exposed COLP records in Brownsville",
            "accounting_note": (
                "11 flood-exposed COLP parcel records. 8 of these overlap the 4 community gardens "
                "and are excluded from separate counting; the remaining 3 are in colp_final_separate.geojson."
            ),
        },
    )

    # 4) 3 separately analyzed COLP sites
    final_enriched = enrich_colp(final_colp, hub_geom, subset="final_separate")
    write_geojson(
        OUT_DIR / "colp_final_separate.geojson",
        gdf_to_features(final_enriched),
        {
            "source_shapefile": "GIS_layers/3_FINAL_COLP.shp",
            "layer": "colp_final_separate",
            "count": len(final_enriched),
            "description": "3 COLP sites analyzed separately (1 open space + 2 vacant lots)",
            "accounting_note": (
                "These 3 sites are counted separately because the other 8 COLP records overlap the "
                "4 community gardens and would double-count those gardens."
            ),
        },
    )

    # Raw hub-candidates shapefile output (open space polygon as provided)
    write_geojson(
        OUT_DIR / "hub_candidates_source.geojson",
        gdf_to_features(hub_source),
        {
            "source_shapefile": "GIS_layers/Brownsville_All_Hub_Candidates.shp",
            "layer": "hub_candidates_source",
            "count": len(hub_source),
            "description": "Source shapefile contents (currently the open-space candidate polygon)",
        },
    )

    # 5) Final 7 Smart Hub candidates for the map
    hub_candidate_features = build_hub_candidates(all_colp, final_colp, hub_source, hub_geom)
    by_type = {}
    for feature in hub_candidate_features:
        space_type = feature["properties"]["space_type"]
        by_type[space_type] = by_type.get(space_type, 0) + 1

    write_geojson(
        OUT_DIR / "smart_hub_candidates.geojson",
        hub_candidate_features,
        {
            "source_shapefiles": [
                "GIS_layers/Brownsville_All_Hub_Candidates.shp",
                "GIS_layers/ALL_COLP_BROWNSVILLE.shp",
                "GIS_layers/3_FINAL_COLP.shp",
            ],
            "layer": "smart_hub_candidates",
            "count": len(hub_candidate_features),
            "by_space_type": by_type,
            "description": "7 final Smart Hub candidate sites: 4 community gardens + 1 open space + 2 vacant lots",
            "accounting_note": (
                "Non-overlapping site set used for hub planning. The 11 COLP flood-exposed records "
                "include 8 garden parcels that roll up into the 4 community gardens."
            ),
            "assembly_note": (
                "Brownsville_All_Hub_Candidates.shp currently provides the open-space polygon; "
                "community gardens and vacant lots are assembled from the official COLP shapefiles "
                "using the team's categorization."
            ),
        },
    )

    # Keep a stable filename used by the earlier prototype as an alias.
    write_geojson(
        OUT_DIR / "smart_garden_hubs.geojson",
        hub_candidate_features,
        {
            "alias_of": "smart_hub_candidates.geojson",
            "layer": "smart_hub_candidates",
            "count": len(hub_candidate_features),
            "description": "Alias of smart_hub_candidates.geojson for backward-compatible loading",
        },
    )

    print(
        "summary:",
        {
            "brownsville_boundary": len(boundary_features),
            "cloudburst_hub_boundary": len(hub_features),
            "colp_all_flood_exposed": len(all_enriched),
            "colp_final_separate": len(final_enriched),
            "smart_hub_candidates": len(hub_candidate_features),
            "by_space_type": by_type,
        },
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
