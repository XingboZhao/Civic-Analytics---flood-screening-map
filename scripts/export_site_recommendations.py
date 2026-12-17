#!/usr/bin/env python3
"""Export THE LIST (Master Framework.xlsx) to public/data/site_recommendations.json.

Reads the workbook without modifying it. Why_It_Fits is tightened to two
sentences from the sheet's own priorities, goal, space, and reference text.
"""

from __future__ import annotations

import json
import re
import shutil
import ssl
import urllib.request
from pathlib import Path

import certifi
import openpyxl

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = ROOT / "Master Framework.xlsx"
SHEET = "THE LIST"
OUTPUT = ROOT / "public" / "data" / "site_recommendations.json"
IMAGE_DIR = ROOT / "public" / "assets" / "sites"
EXISTING_IMAGES = ROOT / "public" / "images" / "sites"
SITE_ORDER = ["G1", "G2", "G3", "G4", "P1", "R1", "R2"]

# Local copies already fetched from NYC Parks GreenThumb pages.
KNOWN_LOCAL = {
    "G1": EXISTING_IMAGES / "G1.jpg",
    "G2": EXISTING_IMAGES / "G2.jpg",
    "G3": EXISTING_IMAGES / "G3.jpg",
    "G4": EXISTING_IMAGES / "G4.jpg",
}

# NYC Parks photo gallery image of Carter G. Woodson Children's Park (park ID B397).
P1_PHOTO = "https://www.nycgovparks.org/photo_gallery/full_size/18632.jpg"
# Lot centroids from public/data/custom/smart_hub_candidates.geojson. No published
# street-level photo exists for these vacant lots, so the export uses NYS orthoimagery.
ORTHO_POINTS = {
    "R1": (-73.907793, 40.661365),
    "R2": (-73.906188, 40.656849),
}
ORTHO_EXPORT = "https://orthos.its.ny.gov/arcgis/rest/services/wms/Latest/MapServer/export"

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())


def cell(value):
    if value is None:
        return None
    if isinstance(value, str):
        text = " ".join(value.split())
        return text or None
    return value


def between(text: str, start: str, end: str) -> str:
    if start not in text:
        return ""
    chunk = text.split(start, 1)[1]
    return chunk.split(end, 1)[0].strip(" .")


def phrase(value: str) -> str:
    return " ".join(value.replace("|", "and").split()).lower()


def tighten_why(text: str) -> str:
    """Turn the workbook paragraph into two sentences without dropping the match logic."""
    source = " ".join(str(text or "").split())
    priorities = phrase(between(source, "Addresses identified site priorities:", "."))
    goal = phrase(between(source, "Supports the primary community goal:", "."))
    available = phrase(between(source, "Available space:", "."))
    required = phrase(between(source, "Required space:", "."))
    approach = source.split("Reference approach:", 1)[-1]
    approach = approach.replace(
        "Implementation remains subject to additional verification.", ""
    ).strip()
    sentences = [part.strip() for part in re.split(r"(?<=[.])\s+", approach) if part.strip()]
    if len(sentences) >= 2:
        second = sentences[1]
        second = second[:1].lower() + second[1:]
        approach = f"{sentences[0].rstrip('.')}; {second}"
    else:
        approach = sentences[0] if sentences else "The reference project uses a comparable intervention."
    if not approach.endswith("."):
        approach += "."

    if "No direct match" in source:
        goal_clause = "though it does not match the recorded primary community goal"
    elif goal:
        goal_clause = f"and supports {goal}"
    else:
        goal_clause = ""

    if available == "unknown" and required:
        space = f"available space on this site is not recorded, while the reference needs {required} space"
    elif available and required and available == required:
        space = f"both the site and the reference are sized for {available} space"
    elif available and required:
        space = f"the site has {available} space and the reference needs {required} space"
    else:
        space = ""

    second = f"It addresses {priorities or 'the recorded site priorities'}"
    if goal_clause:
        second += f" {goal_clause}"
    if space:
        second += f", and {space}"
    return f"{approach} {second}."


def number(value):
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return value
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def load_rows():
    workbook = openpyxl.load_workbook(WORKBOOK, read_only=True, data_only=True)
    sheet = workbook[SHEET]
    rows = sheet.iter_rows(min_row=3, max_row=3, values_only=True)
    headers = [str(value).strip() if value else "" for value in next(rows)]
    records = []
    for raw in sheet.iter_rows(min_row=4, values_only=True):
        if not raw or not raw[0]:
            continue
        record = {headers[index]: cell(raw[index]) for index in range(len(headers)) if headers[index]}
        records.append(record)
    workbook.close()
    return records


def download(url: str, destination: Path, minimum_bytes: int = 20_000) -> bool:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "image/avif,image/webp,image/*,*/*"},
    )
    with urllib.request.urlopen(request, timeout=40, context=SSL_CONTEXT) as response:
        content_type = response.headers.get("Content-Type", "")
        payload = response.read()
    if "image" not in content_type and not payload.startswith(b"\xff\xd8") and not payload.startswith(b"\x89PNG"):
        return False
    if len(payload) < minimum_bytes:
        return False
    destination.write_bytes(payload)
    return True


def ortho_url(lon: float, lat: float) -> str:
    bbox = f"{lon - 0.00055},{lat - 0.00038},{lon + 0.00055},{lat + 0.00038}"
    return (
        f"{ORTHO_EXPORT}?bbox={bbox}&bboxSR=4326&imageSR=4326"
        "&size=900,620&format=jpg&f=image"
    )


def prepare_images() -> dict:
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    status = {}
    for site_id in SITE_ORDER:
        destination = IMAGE_DIR / f"{site_id}.jpg"
        local = KNOWN_LOCAL.get(site_id)
        if local and local.exists():
            shutil.copyfile(local, destination)
            status[site_id] = {
                "image": f"assets/sites/{site_id}.jpg",
                "image_status": "copied",
                "image_note": "NYC Parks GreenThumb street photo of the garden.",
            }
            continue
        saved = False
        note = "No site photograph found; the sidebar uses a styled placeholder."
        status_label = "fallback"
        try:
            if site_id == "P1" and download(P1_PHOTO, destination):
                saved = True
                status_label = "downloaded"
                note = "NYC Parks photograph of Carter G. Woodson Children's Park."
            elif site_id in ORTHO_POINTS:
                lon, lat = ORTHO_POINTS[site_id]
                if download(ortho_url(lon, lat), destination):
                    saved = True
                    status_label = "downloaded"
                    note = "NYS orthoimagery of the vacant lot. No published street-level photo was found."
        except Exception as error:  # noqa: BLE001 — keep the placeholder if the download fails.
            note = f"Photo lookup failed ({error.__class__.__name__}); placeholder used."
        if not saved and destination.exists() and site_id not in KNOWN_LOCAL:
            destination.unlink()
        status[site_id] = {
            "image": f"assets/sites/{site_id}.jpg" if saved else None,
            "image_status": status_label,
            "image_note": note,
        }
    return status


def build():
    grouped = {site_id: [] for site_id in SITE_ORDER}
    for record in load_rows():
        site_id = record.get("Site_ID")
        rank = record.get("Shortlist_Rank")
        if site_id not in grouped or rank not in (1, 2, 3):
            continue
        grouped[site_id].append(
            {
                "site_id": site_id,
                "site_name": record.get("Site_Name"),
                "shortlist_rank": int(rank),
                "case_id": record.get("Case_ID"),
                "reference_project": record.get("Reference_Project"),
                "recommended_intervention": record.get("Recommended_Intervention"),
                "why_it_fits": tighten_why(record.get("Why_It_Fits") or ""),
                "estimated_local_cost": record.get("Estimated_Local_Cost"),
                "nearby_population": number(record.get("Nearby_Population")),
                "population_density": number(record.get("Population_Density")),
                "poverty_rate": number(record.get("Poverty_Rate")),
                "community_impact": record.get("Community_Impact"),
                "priority_score_10": number(record.get("Priority_Score_10")),
                "eligibility_status": record.get("Eligibility_Status"),
                "evidence_level": record.get("Evidence_Level"),
                "who_benefits": record.get("Who_Benefits"),
            }
        )

    images = prepare_images()
    sites = {}
    for site_id in SITE_ORDER:
        ranks = sorted(grouped[site_id], key=lambda item: item["shortlist_rank"])
        if len(ranks) != 3:
            raise SystemExit(f"{site_id} has {len(ranks)} ranks; expected 3.")
        sites[site_id] = {
            "site_id": site_id,
            "site_name": ranks[0]["site_name"],
            "nearby_population": ranks[0]["nearby_population"],
            "population_density": ranks[0]["population_density"],
            "poverty_rate": ranks[0]["poverty_rate"],
            **images[site_id],
            "ranks": ranks,
        }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps({"sites": sites}, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")
    for site_id, site in sites.items():
        print(f"{site_id} image={site['image_status']} ranks={[item['case_id'] for item in site['ranks']]}")
        print(f"  {site['ranks'][0]['why_it_fits']}")


if __name__ == "__main__":
    build()
