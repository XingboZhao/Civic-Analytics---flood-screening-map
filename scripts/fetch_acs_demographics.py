#!/usr/bin/env python3
"""Fetch 2020–2024 ACS 5-Year demographics and join onto Brownsville tracts.

Pulls total population (B01003_001E) and median household income
(B19013_001E) for Kings County census tracts, joins by 11-digit GEOID onto
``public/data/brownsville_census_tracts.geojson``, and writes the enriched
FeatureCollection back in place.

Primary source: U.S. Census Bureau ACS 5-Year API
(``https://api.census.gov/data/2024/acs/acs5``), using ``CENSUS_API_KEY``
from the environment or an optional ``.env`` file. When the key is missing
or the Census API rejects the request, falls back to the public Census
Reporter API for the same ACS 2024 5-year release.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRACTS_PATH = ROOT / "public" / "data" / "brownsville_census_tracts.geojson"
ENV_PATH = ROOT / ".env"

ACS_YEAR = 2024
ACS_DATASET = f"{ACS_YEAR}/acs/acs5"
CENSUS_API_BASE = f"https://api.census.gov/data/{ACS_DATASET}"
CENSUS_REPORTER_URL = "https://api.censusreporter.org/1.0/data/show/acs2024_5yr"

STATE_FIPS = "36"
COUNTY_FIPS = "047"  # Kings County, NY
VARIABLES = {
    "B01003_001E": "total_population",
    "B19013_001E": "median_household_income",
}

# Census ACS suppression / missing sentinel codes.
MISSING_SENTINELS = {
    -666666666,
    -999999999,
    -888888888,
    -555555555,
    -222222222,
    -111111111,
}

USER_AGENT = "SmartStormwaterHub/1.0 (local civic GIS prototype; ACS demographics join)"


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def load_dotenv(path: Path = ENV_PATH) -> None:
    """Lightweight .env loader (KEY=VALUE). Does not override existing env."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        if key and key not in os.environ:
            os.environ[key] = value


def http_get_json(url: str, *, timeout: int = 90) -> object:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json,text/plain,*/*",
        },
    )
    # Prefer direct connection; corporate proxies can 403 public Census hosts.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=timeout) as response:
        body = response.read()
        content_type = (response.headers.get("Content-Type") or "").lower()
        text = body.decode("utf-8", errors="replace")
        if "html" in content_type or text.lstrip().startswith("<"):
            raise RuntimeError(f"Non-JSON response from {url}: {text[:180]!r}")
        return json.loads(text)


def clean_acs_value(raw) -> int | float | None:
    if raw is None or raw == "" or raw == "null":
        return None
    try:
        number = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    if int(number) in MISSING_SENTINELS:
        return None
    # Population is a count; income is dollars. Keep ints when whole numbers.
    if abs(number - round(number)) < 1e-9:
        return int(round(number))
    return number


def geoid11(value) -> str | None:
    if value is None:
        return None
    digits = "".join(ch for ch in str(value) if ch.isdigit())
    if len(digits) >= 11:
        return digits[-11:]
    if len(digits) == 6:
        return f"{STATE_FIPS}{COUNTY_FIPS}{digits}"
    return None


def fetch_from_census_api(api_key: str | None) -> tuple[dict[str, dict], dict]:
    params = {
        "get": "NAME," + ",".join(VARIABLES.keys()),
        "for": "tract:*",
        "in": f"state:{STATE_FIPS}",
        # Census API wants nested `in` params; encode manually below.
    }
    query = (
        f"get={urllib.parse.quote(params['get'])}"
        f"&for=tract:*"
        f"&in=state:{STATE_FIPS}"
        f"&in=county:{COUNTY_FIPS}"
    )
    if api_key:
        query += f"&key={urllib.parse.quote(api_key)}"
    url = f"{CENSUS_API_BASE}?{query}"
    payload = http_get_json(url)
    if not isinstance(payload, list) or len(payload) < 2:
        raise RuntimeError("Census API returned an empty table")

    header = payload[0]
    rows = payload[1:]
    index = {name: i for i, name in enumerate(header)}
    for required in list(VARIABLES) + ["state", "county", "tract"]:
        if required not in index:
            raise RuntimeError(f"Census API missing column {required}: {header}")

    by_geoid: dict[str, dict] = {}
    for row in rows:
        state = str(row[index["state"]]).zfill(2)
        county = str(row[index["county"]]).zfill(3)
        tract = str(row[index["tract"]]).zfill(6)
        geoid = f"{state}{county}{tract}"
        record = {
            "geoid": geoid,
            "tractce": tract,
            "name": row[index.get("NAME", index["tract"])],
            "total_population": clean_acs_value(row[index["B01003_001E"]]),
            "median_household_income": clean_acs_value(row[index["B19013_001E"]]),
        }
        by_geoid[geoid] = record

    meta = {
        "provider": "U.S. Census Bureau API",
        "endpoint": CENSUS_API_BASE,
        "release": "ACS 2024 5-Year Estimates",
        "years": "2020-2024",
        "authenticated": bool(api_key),
        "county": "Kings County, NY (36/047)",
        "record_count": len(by_geoid),
    }
    return by_geoid, meta


def fetch_from_census_reporter() -> tuple[dict[str, dict], dict]:
    # Parent-child geography: all tracts inside Kings County.
    params = {
        "table_ids": "B01003,B19013",
        "geo_ids": f"140|05000US{STATE_FIPS}{COUNTY_FIPS}",
    }
    url = f"{CENSUS_REPORTER_URL}?{urllib.parse.urlencode(params)}"
    payload = http_get_json(url)
    if not isinstance(payload, dict) or "data" not in payload:
        raise RuntimeError("Census Reporter returned unexpected JSON")

    by_geoid: dict[str, dict] = {}
    for geo_key, tables in payload["data"].items():
        # geo_key like 14000US36047000100
        if "US" not in geo_key:
            continue
        geoid = geo_key.split("US", 1)[-1]
        if len(geoid) != 11:
            continue
        pop = None
        income = None
        if isinstance(tables.get("B01003"), dict):
            pop = clean_acs_value(tables["B01003"].get("estimate", {}).get("B01003001"))
        if isinstance(tables.get("B19013"), dict):
            income = clean_acs_value(tables["B19013"].get("estimate", {}).get("B19013001"))
        geography = (payload.get("geography") or {}).get(geo_key) or {}
        by_geoid[geoid] = {
            "geoid": geoid,
            "tractce": geoid[-6:],
            "name": geography.get("name"),
            "total_population": pop,
            "median_household_income": income,
        }

    release = payload.get("release") or {}
    meta = {
        "provider": "Census Reporter API",
        "endpoint": CENSUS_REPORTER_URL,
        "release": release.get("name") or "ACS 2024 5-Year Estimates",
        "years": release.get("years") or "2020-2024",
        "release_id": release.get("id"),
        "authenticated": False,
        "county": "Kings County, NY (36/047)",
        "record_count": len(by_geoid),
        "note": "Fallback used because CENSUS_API_KEY was missing or the Census API request failed.",
    }
    return by_geoid, meta


def fetch_acs_tracts() -> tuple[dict[str, dict], dict]:
    load_dotenv()
    api_key = os.environ.get("CENSUS_API_KEY") or os.environ.get("CENSUS_KEY")
    errors: list[str] = []

    if api_key:
        try:
            return fetch_from_census_api(api_key)
        except Exception as exc:  # noqa: BLE001 - surface and fall through
            errors.append(f"Census API (keyed): {exc}")
    else:
        errors.append("CENSUS_API_KEY not set; trying Census API without a key, then Census Reporter.")
        try:
            return fetch_from_census_api(None)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Census API (no key): {exc}")

    try:
        return fetch_from_census_reporter()
    except Exception as exc:  # noqa: BLE001
        errors.append(f"Census Reporter: {exc}")
        joined = " | ".join(errors)
        raise RuntimeError(f"Unable to fetch ACS demographics. {joined}") from exc


def quantile_breaks(values: list[float], classes: int = 5) -> list[float]:
    """Return interior quantile breaks for a MapLibre step expression."""
    if not values:
        return []
    ordered = sorted(values)
    if len(ordered) == 1:
        return []
    breaks = []
    for i in range(1, classes):
        position = i * (len(ordered) - 1) / classes
        low = math.floor(position)
        high = min(low + 1, len(ordered) - 1)
        frac = position - low
        value = ordered[low] * (1 - frac) + ordered[high] * frac
        rounded = int(round(value))
        if not breaks or rounded > breaks[-1]:
            breaks.append(rounded)
    return breaks


def join_to_tracts(acs_by_geoid: dict[str, dict], acs_meta: dict) -> dict:
    if not TRACTS_PATH.exists():
        raise FileNotFoundError(f"Missing tracts GeoJSON: {TRACTS_PATH}")

    collection = json.loads(TRACTS_PATH.read_text(encoding="utf-8"))
    features = collection.get("features") or []
    if not features:
        raise RuntimeError("Brownsville tracts GeoJSON has no features")

    matched = 0
    missing = []
    populations: list[float] = []
    incomes: list[float] = []

    for feature in features:
        props = feature.setdefault("properties", {})
        geoid = geoid11(props.get("geoid") or props.get("GEOID") or props.get("boroct2020"))
        if not geoid:
            missing.append(str(props.get("ctlabel")))
            continue

        # Normalize GEOID storage as zero-padded string for stable joins/display.
        props["geoid"] = geoid
        props["tractce"] = geoid[-6:]
        props["acs_year"] = ACS_YEAR
        props["acs_release"] = acs_meta.get("release")
        props["acs_years"] = acs_meta.get("years")
        props["acs_source"] = "U.S. Census Bureau, 2020–2024 ACS 5-Year Estimates"

        record = acs_by_geoid.get(geoid)
        if not record:
            props["total_population"] = None
            props["median_household_income"] = None
            props["acs_matched"] = False
            missing.append(geoid)
            continue

        pop = record.get("total_population")
        income = record.get("median_household_income")
        props["total_population"] = pop
        props["median_household_income"] = income
        props["acs_matched"] = True
        if record.get("name"):
            props["acs_name"] = record["name"]
        matched += 1
        if pop is not None:
            populations.append(float(pop))
        if income is not None:
            incomes.append(float(income))

    total_population = int(sum(populations)) if populations else None
    mean_population = round(sum(populations) / len(populations)) if populations else None
    mean_median_income = round(sum(incomes) / len(incomes)) if incomes else None
    # Median of tract medians — a simple multi-tract summary when a true area median is unavailable.
    median_of_medians = None
    if incomes:
        ordered = sorted(incomes)
        mid = len(ordered) // 2
        if len(ordered) % 2:
            median_of_medians = int(ordered[mid])
        else:
            median_of_medians = int(round((ordered[mid - 1] + ordered[mid]) / 2))

    metadata = collection.get("metadata") or {}
    metadata.update(
        {
            "layer": "brownsville_census_tracts",
            "acs": {
                **acs_meta,
                "variables": {
                    "total_population": "B01003_001E",
                    "median_household_income": "B19013_001E",
                },
                "citation": "U.S. Census Bureau, 2020–2024 ACS 5-Year Estimates",
                "matched_tracts": matched,
                "total_tracts": len(features),
                "unmatched_geoids": missing,
                "breaks": {
                    "total_population": quantile_breaks(populations),
                    "median_household_income": quantile_breaks(incomes),
                },
                "summary": {
                    "total_population": total_population,
                    "mean_tract_population": mean_population,
                    "mean_median_household_income": mean_median_income,
                    "median_of_tract_median_household_income": median_of_medians,
                    "tracts_with_population": len(populations),
                    "tracts_with_income": len(incomes),
                },
                "joined_at": now_iso(),
            },
        }
    )
    collection["metadata"] = metadata
    return collection


def main() -> int:
    print(f"Fetching ACS {ACS_YEAR} 5-Year estimates for Kings County tracts…")
    acs_by_geoid, acs_meta = fetch_acs_tracts()
    print(
        f"  source={acs_meta.get('provider')} release={acs_meta.get('release')} "
        f"records={acs_meta.get('record_count')}"
    )

    collection = join_to_tracts(acs_by_geoid, acs_meta)
    TRACTS_PATH.write_text(json.dumps(collection, separators=(",", ":")), encoding="utf-8")
    summary = collection["metadata"]["acs"]["summary"]
    print(f"wrote {TRACTS_PATH.relative_to(ROOT)}")
    print(
        f"  matched={collection['metadata']['acs']['matched_tracts']}/"
        f"{collection['metadata']['acs']['total_tracts']} "
        f"total_pop={summary.get('total_population')} "
        f"mean_median_income={summary.get('mean_median_household_income')}"
    )
    unmatched = collection["metadata"]["acs"].get("unmatched_geoids") or []
    if unmatched:
        print(f"  unmatched: {unmatched}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
