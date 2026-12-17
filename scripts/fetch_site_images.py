#!/usr/bin/env python3
"""Download a site photo for each Brownsville candidate in Master Framework.xlsx.

Reads Source_URL on the SITE INVENTORY sheet, prefers NYC Parks and GrowNYC
pages over open-data catalog links, and saves the main garden or park photo
to public/images/sites/{Site_ID}.jpg.
"""

from __future__ import annotations

import html as html_lib
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = ROOT / "Master Framework.xlsx"
OUT_DIR = ROOT / "public" / "images" / "sites"

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
SKIP_URL_MARKERS = ("data.cityofnewyork.us",)
REJECT_IMAGE_MARKERS = (
    "logo",
    "icon",
    "sprite",
    "favicon",
    "social",
    "badge",
    "greenthumb",
    "nyc-parks-logo",
    "accessibility",
    "pixel",
    "spacer",
    "emoji",
)
MIN_IMAGE_BYTES = 20_000


def ssl_context() -> ssl.SSLContext:
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


CTX = ssl_context()


def fetch(url: str, *, accept: str) -> tuple[bytes, str]:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": accept,
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    with urllib.request.urlopen(request, timeout=40, context=CTX) as response:
        payload = response.read()
        content_type = response.headers.get("Content-Type", "")
        return payload, content_type


def col_index(ref: str) -> tuple[int, int]:
    letters = "".join(ch for ch in ref if ch.isalpha())
    row = int("".join(ch for ch in ref if ch.isdigit()))
    number = 0
    for char in letters:
        number = number * 26 + ord(char) - 64
    return number, row


def load_inventory() -> list[dict]:
    if not WORKBOOK.exists():
        raise FileNotFoundError(f"Missing workbook: {WORKBOOK}")
    with zipfile.ZipFile(WORKBOOK) as archive:
        shared_root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
        strings = [
            "".join((node.text or "") for node in item.iter(f"{NS}t"))
            for item in shared_root.findall(f"{NS}si")
        ]
        sheet = ET.fromstring(archive.read("xl/worksheets/sheet2.xml"))

    cells: dict[tuple[int, int], str] = {}
    for cell in sheet.iter(f"{NS}c"):
        ref = cell.attrib.get("r")
        if not ref:
            continue
        col, row = col_index(ref)
        value_node = cell.find(f"{NS}v")
        if value_node is None or value_node.text is None:
            continue
        raw = value_node.text
        if cell.attrib.get("t") == "s":
            raw = strings[int(raw)]
        cells[(row, col)] = raw

    header_row = next(row for (row, col), value in cells.items() if value == "Site_ID")
    headers = {col: value for (row, col), value in cells.items() if row == header_row}
    name_to_col = {name: col for col, name in headers.items()}
    records = []
    for row in sorted({r for (r, _) in cells if r > header_row}):
        site_id = cells.get((row, name_to_col["Site_ID"]), "").strip()
        if not site_id:
            continue
        records.append(
            {
                "site_id": site_id,
                "site_name": cells.get((row, name_to_col["Site_Name"]), "").strip(),
                "source_url": cells.get((row, name_to_col["Source_URL"]), "").strip(),
            }
        )
    return records


def split_urls(value: str) -> list[str]:
    parts = []
    for piece in re.split(r"\s*\|\s*", value or ""):
        piece = piece.strip()
        if piece.startswith("http://") or piece.startswith("https://"):
            parts.append(piece)
    return parts


def page_rank(url: str) -> int | None:
    lowered = url.lower()
    if any(marker in lowered for marker in SKIP_URL_MARKERS):
        return None
    if lowered.endswith(".pdf") or ".pdf?" in lowered or "/pdf/" in lowered:
        return None
    if "nycgovparks.org" in lowered and "/opportunities/volunteer/group/" in lowered:
        return 0
    if "nycgovparks.org" in lowered:
        return 1
    if "grownyc.org" in lowered and not lowered.rstrip("/").endswith("/locations"):
        return 2
    if "grownyc.org" in lowered:
        return 3
    return 4


def site_tokens(site_name: str) -> list[str]:
    tokens = []
    for word in re.findall(r"[A-Za-z][A-Za-z'-]{3,}", site_name):
        lowered = word.lower().strip("'")
        if lowered in {"street", "avenue", "garden", "community", "park", "children", "childrens", "pilot", "parcel", "sutter"}:
            continue
        tokens.append(lowered)
    return tokens


def is_rejected_image(url: str, alt: str = "") -> bool:
    blob = f"{url} {alt}".lower()
    return any(marker in blob for marker in REJECT_IMAGE_MARKERS)


def absolute_url(page_url: str, raw: str) -> str:
    cleaned = html_lib.unescape(raw.strip())
    return urllib.parse.urljoin(page_url, cleaned)


def extract_candidates(page_url: str, markup: str, site_name: str) -> list[tuple[int, str, str]]:
    tokens = site_tokens(site_name)
    dedicated = "nycgovparks.org/opportunities/volunteer/group/" in page_url.lower()
    found: list[tuple[int, str, str]] = []

    def consider(score: int, raw_url: str, alt: str) -> None:
        if not raw_url or raw_url.startswith("data:"):
            return
        url = absolute_url(page_url, raw_url)
        if is_rejected_image(url, alt):
            return
        alt_l = alt.lower()
        if any(token in alt_l for token in tokens):
            score += 80
        if any(token in url.lower() for token in tokens):
            score += 30
        if not dedicated and score < 70:
            return
        found.append((score, url, alt))

    for tag in re.findall(r"<meta\b[^>]*>", markup, flags=re.I):
        if not re.search(r"property=[\"']og:image[\"']|name=[\"']twitter:image[\"']", tag, re.I):
            continue
        content = re.search(r"content=[\"']([^\"']+)[\"']", tag, re.I)
        if content:
            consider(60, content.group(1), "og:image")

    for tag in re.findall(r"<img\b[^>]*>", markup, flags=re.I):
        alt_match = re.search(r"alt=[\"']([^\"']*)[\"']", tag, re.I)
        alt = html_lib.unescape(alt_match.group(1)) if alt_match else ""
        src_match = re.search(r"\bsrc=[\"']([^\"']+)[\"']", tag, re.I)
        score = 20
        classes = re.search(r"class=[\"']([^\"']+)[\"']", tag, re.I)
        class_name = classes.group(1).lower() if classes else ""
        if any(word in class_name for word in ("viewer", "photo", "hero", "gallery", "primary")):
            score += 50
        if re.search(r"width=[\"'](\d+)", tag) and int(re.search(r"width=[\"'](\d+)", tag).group(1)) >= 400:
            score += 15
        if src_match:
            consider(score, src_match.group(1), alt)

    found.sort(key=lambda item: item[0], reverse=True)
    unique = []
    seen = set()
    for item in found:
        if item[1] in seen:
            continue
        seen.add(item[1])
        unique.append(item)
    return unique


def image_extension(payload: bytes, content_type: str) -> str | None:
    if payload.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if payload.startswith(b"\x89PNG"):
        return ".png"
    if payload.startswith(b"RIFF") and payload[8:12] == b"WEBP":
        return ".webp"
    if "jpeg" in content_type:
        return ".jpg"
    if "png" in content_type:
        return ".png"
    if "webp" in content_type:
        return ".webp"
    return None


def save_image(site_id: str, payload: bytes, extension: str) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for existing in OUT_DIR.glob(f"{site_id}.*"):
        existing.unlink()
    path = OUT_DIR / f"{site_id}{extension}"
    path.write_bytes(payload)
    return path


def photo_for_site(record: dict) -> dict:
    urls = split_urls(record["source_url"])
    ranked = []
    for url in urls:
        rank = page_rank(url)
        if rank is None:
            continue
        ranked.append((rank, url))
    ranked.sort(key=lambda item: item[0])
    notes = []
    if not ranked:
        return {"status": "no-photo", "detail": "No photo webpage after skipping dataset and PDF links."}

    for _, page_url in ranked:
        try:
            body, content_type = fetch(page_url, accept="text/html,application/xhtml+xml")
        except Exception as exc:  # noqa: BLE001
            notes.append(f"{page_url} failed ({exc.__class__.__name__})")
            continue
        if "html" not in content_type and not body.lstrip().startswith(b"<"):
            notes.append(f"{page_url} was not HTML")
            continue
        markup = body.decode("utf-8", errors="replace")
        candidates = extract_candidates(page_url, markup, record["site_name"])
        if not candidates:
            notes.append(f"{page_url} had no site photo")
            continue
        for _score, image_url, alt in candidates[:4]:
            try:
                payload, image_type = fetch(image_url, accept="image/avif,image/webp,image/*,*/*")
            except Exception as exc:  # noqa: BLE001
                notes.append(f"image failed ({exc.__class__.__name__})")
                continue
            extension = image_extension(payload, image_type.lower())
            if extension is None or len(payload) < MIN_IMAGE_BYTES:
                notes.append(f"rejected small or non-image response from {image_url}")
                continue
            path = save_image(record["site_id"], payload, extension)
            return {
                "status": "saved",
                "path": path.relative_to(ROOT).as_posix(),
                "page": page_url,
                "image": image_url,
                "alt": alt,
                "bytes": len(payload),
            }
    detail = "; ".join(notes) if notes else "No usable photo on the prioritized pages."
    return {"status": "no-photo", "detail": detail, "page": ranked[0][1]}


def main() -> int:
    records = load_inventory()
    print(f"SITE INVENTORY rows: {len(records)}")
    saved = []
    missing = []
    for record in records:
        print(f"\n{record['site_id']}  {record['site_name']}")
        result = photo_for_site(record)
        if result["status"] == "saved":
            saved.append((record, result))
            print(f"  saved {result['path']} ({result['bytes']} bytes)")
            print(f"  page  {result['page']}")
        else:
            missing.append((record, result))
            print(f"  no photo — {result['detail']}")

    print("\nSummary")
    print(f"  with a photo: {len(saved)}")
    for record, result in saved:
        print(f"    {record['site_id']}  {result['path']}")
    print(f"  no photo available: {len(missing)}")
    for record, _result in missing:
        print(f"    {record['site_id']}  {record['site_name']}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
