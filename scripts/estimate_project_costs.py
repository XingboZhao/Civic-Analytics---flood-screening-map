#!/usr/bin/env python3
"""Build a formula-driven Brownsville cost workbook from Master Framework.xlsx.

Reads BENCHMARK, SITE INVENTORY, and THE LIST. Writes Brownsville_Cost_Estimates.xlsx.
Does not modify Master Framework.xlsx and does not touch the website.

Run:
    .venv/bin/python scripts/estimate_project_costs.py
"""

from __future__ import annotations

import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

try:
    from openpyxl import Workbook
    from openpyxl.comments import Comment
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation
except ImportError:
    sys.exit(
        "openpyxl is required. Run: .venv/bin/pip install openpyxl"
    )

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "Master Framework.xlsx"
OUTPUT = ROOT / "Brownsville_Cost_Estimates.xlsx"

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL_NS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
OFFICE_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

ASM = "Assumptions & Rates"
BENCH = "Benchmark Cost Breakdown"
SITES = "Brownsville Site Estimates"
EXEC = "Executive Summary"

HEADER_FILL = PatternFill("solid", fgColor="1F4E46")
HEADER_FONT = Font(bold=True, color="FFFFFF", name="Calibri", size=10)
SECTION_FILL = PatternFill("solid", fgColor="E4EFEA")
SECTION_FONT = Font(bold=True, color="1F4E46", name="Calibri", size=12)
INPUT_FILL = PatternFill("solid", fgColor="FFF3C4")
RECOMMENDED_FILL = PatternFill("solid", fgColor="D9EAD3")
TOTAL_FILL = PatternFill("solid", fgColor="1F4E46")
TOTAL_FONT = Font(bold=True, color="FFFFFF", name="Calibri", size=10)
UNADJ_FILL = PatternFill("solid", fgColor="7B4B2A")
LABEL_FONT = Font(name="Calibri", size=10)
BOLD = Font(bold=True, name="Calibri", size=10)
NOTE_FONT = Font(italic=True, color="595959", name="Calibri", size=10)
TITLE_FONT = Font(bold=True, name="Calibri", size=16, color="1F4E46")
THIN = Border(
    left=Side(style="thin", color="D0D7D4"),
    right=Side(style="thin", color="D0D7D4"),
    top=Side(style="thin", color="D0D7D4"),
    bottom=Side(style="thin", color="D0D7D4"),
)
WRAP = Alignment(wrap_text=True, vertical="center")
LEFT = Alignment(vertical="center", wrap_text=True)
CENTER = Alignment(wrap_text=True, vertical="center", horizontal="center")

USD = '"$"#,##0'
USD2 = '"$"#,##0.00'
PCT = "0.0%"
NUM = "#,##0.0"
RATIO = "0.000"
INT = "0"

# Quantity inputs. Yellow cells on the benchmark sheet. Zero unless a case sets them.
QTY_KEYS = [
    "gal",
    "systems",
    "gutter_lf",
    "shade_n",
    "beds",
    "soil_cy",
    "mulch_cy",
    "sip_n",
    "paver_m2",
    "rg_m2",
    "bioswale_m2",
    "plant_m2",
    "trees",
    "trenches",
    "porous_m2",
    "precast_m3",
    "stone_m3",
    "pumps",
    "sensors",
    "furniture",
    "barrier_m2",
    "grid_m2",
    "seats",
    "planters",
    "pipe_lf",
    "surface_m3",
    "ex_cy",
    "prep_hours",
    "crew_n",
    "dob_code",
    "parks_flag",
    "dep_flag",
    "backflow_n",
    "maint_hours",
    "filter_kits",
    "pump_services",
    "vacuum_events",
    "replenish_cy",
]

EQUIP_LINES = [
    ("equip_cisterns", "Cisterns $", [("gal", "MAT_GAL")]),
    ("equip_kits", "Kits and diverters $", [("systems", "MAT_TANKKIT"), ("systems", "MAT_FLUSH")]),
    ("equip_gutters", "Gutters $", [("gutter_lf", "MAT_GUTTER")]),
    ("equip_shade", "Shade structures $", [("shade_n", "MAT_SHADE")]),
    ("equip_beds", "Raised beds $", [("beds", "MAT_BED")]),
    ("equip_soil", "Soil and mulch $", [("soil_cy", "MAT_SOIL"), ("mulch_cy", "MAT_MULCH")]),
    ("equip_sip", "Sub-irrigated planters $", [("sip_n", "MAT_SIP")]),
    (
        "equip_pave",
        "Pavement materials $",
        [("paver_m2", "MAT_PAVER"), ("porous_m2", "MAT_POROUS"), ("grid_m2", "MAT_GRID")],
    ),
    (
        "equip_green",
        "Bioretention and plants $",
        [
            ("rg_m2", "MAT_RG"),
            ("bioswale_m2", "MAT_BIOSWALE"),
            ("rg_m2", "MAT_PLANT"),
            ("bioswale_m2", "MAT_PLANT"),
            ("plant_m2", "MAT_PLANT"),
            ("barrier_m2", "MAT_PLANT"),
            ("barrier_m2", "MAT_BARRIER"),
            ("pipe_lf", "MAT_PIPE"),
        ],
    ),
    ("equip_trees", "Trees and trench materials $", [("trees", "MAT_TREE"), ("trenches", "MAT_TRENCH")]),
    (
        "equip_vault",
        "Underground storage materials $",
        [("precast_m3", "MAT_PRECAST"), ("stone_m3", "MAT_STONE")],
    ),
    ("equip_pumps", "Pumps $", [("pumps", "MAT_PUMP")]),
    ("equip_sensors", "Sensors and valves $", [("sensors", "MAT_SENSOR")]),
    (
        "equip_furn",
        "Furnishings $",
        [("furniture", "MAT_FURN"), ("seats", "MAT_SEAT"), ("planters", "MAT_PLANTER")],
    ),
    ("equip_backflow", "Backflow devices $", [("backflow_n", "MAT_BACKFLOW")]),
    ("equip_basin", "Basin surface finish $", [("basin_m2", "MAT_BASIN")]),
]

SPEC_LINES = [
    ("spec_plumb", "Plumbing subcontract $", [("systems", "SUB_PLUMB")]),
    ("spec_pave", "Paving subcontract $", [("paver_m2", "SUB_PAVE"), ("porous_m2", "SUB_POROUS")]),
    ("spec_elec", "Electrical subcontract $", [("pumps", "SUB_ELEC"), ("sensors", "SUB_SENSOR")]),
    (
        "spec_store",
        "Storage install subcontract $",
        [("precast_m3", "SUB_PRECAST"), ("stone_m3", "SUB_STONE")],
    ),
    ("spec_trench", "Tree-trench subcontract $", [("trenches", "SUB_TRENCH")]),
    (
        "spec_grade",
        "Grading and basin subcontract $",
        [("grading_m2", "SUB_GRADE"), ("basin_m2", "SUB_BASIN")],
    ),
    ("spec_bio", "Bioswale subcontract $", [("bioswale_m2", "SUB_BIOSWALE")]),
]

HOUR_TERMS = [
    ("beds", "HR_BED"),
    ("systems", "HR_SYSTEM"),
    ("gutter_lf", "HR_GUTTER"),
    ("shade_n", "HR_SHADE"),
    ("sip_n", "HR_SIP"),
    ("rg_m2", "HR_PLANT"),
    ("bioswale_m2", "HR_PLANT"),
    ("plant_m2", "HR_PLANT"),
    ("barrier_m2", "HR_PLANT"),
    ("furniture", "HR_FURN"),
    ("trees", "HR_TREE"),
    ("seats", "HR_SEAT"),
    ("planters", "HR_PLANTER"),
    ("grid_m2", "HR_GRID"),
    ("paver_m2", "HR_PAVE_FINISH"),
    ("porous_m2", "HR_POROUS_FINISH"),
    ("sensors", "HR_SENSOR"),
    ("prep_hours", None),
]

HYBRID_DIRECT_KEYS = [
    "equipment",
    "direct_labor",
    "specialty_h",
    "permits",
    "burden",
    "liability",
    "freight",
    "mobilization",
    "haul",
]


def Q(**kwargs):
    unknown = set(kwargs) - set(QTY_KEYS)
    if unknown:
        raise SystemExit(f"Unknown quantity fields: {sorted(unknown)}")
    base = {key: 0 for key in QTY_KEYS}
    base.update(kwargs)
    return base


# Planning quantities interpreted from each BENCHMARK narrative.
# checks must appear in that case's text or the script stops.
# estimated_area is used only when the case text has no m² figure.
CASES = [
    {
        "id": "CG01",
        "checks": ["492 m2", "1,500 gallons", "35 raised"],
        "tier": "Default",
        "estimated_area": None,
        "area_note": "",
        "qty_note": (
            "Counted 1,500 gallons, two harvesting systems, 35 raised beds, and one shade "
            "structure from the case text. Gutter length (80 ft), 1.5 cubic yards of soil per "
            "bed, and crew time are planning allowances for that scope. Priced as a paid crew, "
            "even though the case used volunteers."
        ),
        "qty": Q(
            gal=1500, systems=2, gutter_lf=80, shade_n=1, beds=35, soil_cy=52.5, mulch_cy=6,
            prep_hours=16, crew_n=8, ex_cy=6, dob_code=1, parks_flag=1, dep_flag=1,
            maint_hours=24, filter_kits=4, replenish_cy=2,
        ),
    },
    {
        "id": "CG02",
        "checks": ["200 gallons", "100-gallon"],
        "tier": "Low",
        "estimated_area": 100,
        "area_note": (
            "Works area is not stated. 100 m² is the planning footprint of two shade-roof "
            "collection systems, not the whole garden. Replace this cell if you have a survey."
        ),
        "qty_note": (
            "Counted two 100-gallon systems (200 gallons combined) on existing shade roofs. "
            "Gutter length is a planning allowance for a repair-and-expand job."
        ),
        "qty": Q(
            gal=200, systems=2, gutter_lf=36, prep_hours=8, crew_n=4, ex_cy=1,
            dob_code=1, parks_flag=1, maint_hours=16, filter_kits=2,
        ),
    },
    {
        "id": "CG03",
        "checks": ["37 to 79 gallons"],
        "tier": "Low",
        "estimated_area": 36,
        "area_note": (
            "Site area is not stated. 36 m² covers the three monitored beds plus working access. "
            "Storage sits inside each planter, so it is not also priced as a cistern."
        ),
        "qty_note": (
            "Counted three sub-irrigated beds, the monitored set in the case text. "
            "Gallon range is 37–79 per unit and is covered by the planter kit price."
        ),
        "qty": Q(
            sip_n=3, prep_hours=6, crew_n=4, dob_code=1, maint_hours=18, filter_kits=1,
        ),
    },
    {
        "id": "CG04",
        "checks": ["292 m2", "bioswale"],
        "tier": "High",
        "estimated_area": None,
        "area_note": "",
        "qty_note": (
            "Site area 292 m² is recorded. Paver, rain-garden, and street-edge bioswale areas "
            "are a planning split of that renovation, not a survey. The 150,000-gallon figure "
            "is design capture, not a tank, so it is not priced as storage."
        ),
        "qty": Q(
            paver_m2=90, rg_m2=45, bioswale_m2=22, pipe_lf=40, prep_hours=12, crew_n=5,
            ex_cy=18, dob_code=2, parks_flag=1, dep_flag=1, maint_hours=40,
            replenish_cy=3, vacuum_events=1,
        ),
    },
    {
        "id": "CG05",
        "checks": ["permeable", "rain garden"],
        "tier": "Low",
        "estimated_area": 70,
        "area_note": (
            "Garden area is not stated. 70 m² is the walkway and rain garden only."
        ),
        "qty_note": (
            "Counted a recycled-grid walkway and one rain garden. Areas are planning quantities "
            "for the work the case describes, not the whole garden."
        ),
        "qty": Q(
            grid_m2=55, rg_m2=12, prep_hours=8, crew_n=6, ex_cy=3, dob_code=1,
            parks_flag=1, maint_hours=14, replenish_cy=1,
        ),
    },
    {
        "id": "OS01",
        "checks": ["rain gardens", "tree trenches"],
        "tier": "Default",
        "estimated_area": 200,
        "area_note": (
            "Playground area is not stated. 200 m² is the green-infrastructure footprint "
            "(rain gardens and in-park tree trenches), not the whole playground."
        ),
        "qty_note": (
            "Counted about 80 m² of rain garden, four in-park tree trenches, and six trees. "
            "Trench prices are for park land, not an NYC right-of-way DEP bioswale."
        ),
        "qty": Q(
            rg_m2=80, trenches=4, trees=6, prep_hours=10, crew_n=5, ex_cy=8,
            dob_code=2, parks_flag=1, dep_flag=1, maint_hours=36, replenish_cy=2,
        ),
    },
    {
        "id": "OS02",
        "checks": ["750 m3", "250 m3", "pumps"],
        "tier": "High",
        "estimated_area": 1800,
        "area_note": (
            "Square area is not stated. 1,800 m² is a planning size for a public square with "
            "250 m³ of surface storage. Basin area is that volume divided by the depth assumption."
        ),
        "qty_note": (
            "750 m³ combined storage is recorded: 250 m³ is the sunken surface and 500 m³ is "
            "priced as precast underground storage. Two pumps are inferred from the maintenance "
            "text, which calls for pump inspection. Seating and planting are planning quantities."
        ),
        "qty": Q(
            precast_m3=500, surface_m3=250, seats=8, plant_m2=150, pumps=2, prep_hours=20,
            crew_n=6, dob_code=3, parks_flag=1, dep_flag=1, maint_hours=80,
            pump_services=2, filter_kits=2,
        ),
    },
    {
        "id": "OS03",
        "checks": ["porous pavement", "945,000 gallons"],
        "tier": "High",
        "estimated_area": 520,
        "area_note": (
            "Park area is not stated. 520 m² is one basketball court plus a bioretention edge. "
            "The 945,000-gallon figure is a combined-project design estimate, not a tank volume."
        ),
        "qty_note": (
            "Counted about 436 m² of porous court, a 40 m³ stone infiltration bed, and 35 m² "
            "of bioretention. Vacuum sweeps are in annual maintenance, not capital."
        ),
        "qty": Q(
            porous_m2=436, stone_m3=40, rg_m2=35, prep_hours=8, crew_n=4,
            dob_code=2, parks_flag=1, dep_flag=1, maint_hours=16, vacuum_events=2,
        ),
    },
    {
        "id": "OS04",
        "checks": ["200,000 liters"],
        "tier": "High",
        "estimated_area": 450,
        "area_note": (
            "Playground area is not stated. 450 m² is the planning footprint over a 200 m³ tank. "
            "200,000 liters is the recorded storage volume."
        ),
        "qty_note": (
            "Counted a 200 m³ underground tank, rain gardens, one irrigation pump, and one "
            "backflow device because stored water is reused for irrigation."
        ),
        "qty": Q(
            precast_m3=200, rg_m2=40, pumps=1, trees=4, pipe_lf=30, prep_hours=10, crew_n=4,
            backflow_n=1, dob_code=3, parks_flag=1, dep_flag=1, maint_hours=48,
            pump_services=1, filter_kits=2,
        ),
    },
    {
        "id": "OS05",
        "checks": ["232 m2", "two stormwater planters"],
        "tier": "Default",
        "estimated_area": None,
        "area_note": "",
        "qty_note": (
            "232 m² and two stormwater planters are recorded. Permeable paving, planting, and "
            "seating are a planning split of that pocket park."
        ),
        "qty": Q(
            planters=2, paver_m2=40, plant_m2=50, seats=4, prep_hours=8, crew_n=4, ex_cy=4,
            dob_code=2, parks_flag=1, dep_flag=1, maint_hours=28, replenish_cy=1,
        ),
    },
    {
        "id": "VL01",
        "checks": ["nine vacant"],
        "tier": "Default",
        "estimated_area": 2520,
        "area_note": (
            "Lot area is not stated. 2,520 m² = 9 lots × 280 m², a typical Cleveland residential lot."
        ),
        "qty_note": (
            "Counted nine shallow rain gardens (about 20 m² each), native planting, about 20 cubic "
            "yards of soil amendment per lot, and one tree per lot. Three lots were later redeveloped; "
            "this prices the original nine-lot installation."
        ),
        "qty": Q(
            rg_m2=180, plant_m2=720, soil_cy=180, trees=9, prep_hours=24, crew_n=6, ex_cy=40,
            dob_code=1, dep_flag=1, maint_hours=60, replenish_cy=4,
        ),
    },
    {
        "id": "VL02",
        "checks": ["rainwater harvesting", "outdoor furniture"],
        "tier": "Low",
        "estimated_area": 800,
        "area_note": (
            "Park area is not stated. 800 m² is a planning size for a temporary community park."
        ),
        "qty_note": (
            "The case documents rainwater harvesting, planting, recreation, and furniture without "
            "counts. 400 gallons, one system, 180 m² of planting, and two furniture sets are "
            "planning quantities. Edit the yellow cells to match a survey."
        ),
        "qty": Q(
            gal=400, systems=1, gutter_lf=30, plant_m2=180, furniture=2, prep_hours=12,
            crew_n=5, dob_code=1, maint_hours=36, filter_kits=2,
        ),
    },
    {
        "id": "VL03",
        "checks": ["103 m3"],
        "tier": "High",
        "estimated_area": 700,
        "area_note": (
            "Pocket-park area is not stated. 700 m² is a planning size. 103 m³ is recorded storage."
        ),
        "qty_note": (
            "103 m³ is priced as a stone storage trench, not a precast vault. Paths, seating, "
            "and trees are inferred from pathways and community gathering areas."
        ),
        "qty": Q(
            stone_m3=103, rg_m2=40, grid_m2=80, furniture=1, seats=2, trees=6,
            prep_hours=12, crew_n=5, ex_cy=10, dob_code=2, dep_flag=1,
            maint_hours=32, replenish_cy=2,
        ),
    },
    {
        "id": "VL04",
        "checks": ["729 m2", "34 additional trees"],
        "tier": "High",
        "estimated_area": None,
        "area_note": "",
        "qty_note": (
            "729 m² of engineered growing media and 34 trees are recorded. The 217 m³ figure is "
            "reported berm capacity, not a buried tank, so it is not priced as precast. Pathways "
            "and seating are planning quantities. Contingency is the high tier because the case "
            "is a capped contaminated site."
        ),
        "qty": Q(
            barrier_m2=729, trees=34, seats=6, grid_m2=120, soil_cy=60, prep_hours=16,
            crew_n=6, dob_code=2, dep_flag=1, maint_hours=40, replenish_cy=3,
        ),
    },
    {
        "id": "VL05",
        "checks": ["ten vacant", "37,854 liters"],
        "tier": "Low",
        "estimated_area": 3000,
        "area_note": (
            "Lot area is not stated. 3,000 m² = 10 lots × 300 m². The 37,854-liter figure is a "
            "design runoff reduction, not storage."
        ),
        "qty_note": (
            "Counted meadow planting on about half the area, soil to establish it, and one tree "
            "per lot. The case says trees were planted but does not give a count."
        ),
        "qty": Q(
            plant_m2=1500, trees=10, soil_cy=30, prep_hours=20, crew_n=4, dob_code=1,
            maint_hours=48, replenish_cy=2,
        ),
    },
]


def col_index(ref: str) -> tuple[int, int]:
    letters = "".join(ch for ch in ref if ch.isalpha())
    row = int("".join(ch for ch in ref if ch.isdigit()))
    number = 0
    for char in letters:
        number = number * 26 + ord(char) - 64
    return number, row


def sheet_targets(archive: zipfile.ZipFile) -> dict[str, str]:
    workbook = ET.fromstring(archive.read("xl/workbook.xml"))
    rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    rid_to_target = {
        rel.attrib["Id"]: rel.attrib["Target"] for rel in rels.findall(f"{REL_NS}Relationship")
    }
    targets = {}
    for sheet in workbook.findall(f"{NS}sheets/{NS}sheet"):
        name = sheet.attrib["name"]
        target = rid_to_target[sheet.attrib[f"{OFFICE_REL}id"]]
        if not target.startswith("xl/"):
            target = "xl/" + target.lstrip("/")
        targets[name] = target
    return targets


def load_sheet(archive: zipfile.ZipFile, path: str) -> dict[tuple[int, int], str]:
    shared_root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
    strings = [
        "".join((node.text or "") for node in item.iter(f"{NS}t"))
        for item in shared_root.findall(f"{NS}si")
    ]
    sheet = ET.fromstring(archive.read(path))
    cells: dict[tuple[int, int], str] = {}
    for cell in sheet.iter(f"{NS}c"):
        ref = cell.attrib.get("r")
        if not ref:
            continue
        col, row = col_index(ref)
        value_node = cell.find(f"{NS}v")
        if value_node is None or value_node.text is None:
            inline = cell.find(f"{NS}is")
            if inline is not None:
                cells[(row, col)] = "".join((node.text or "") for node in inline.iter(f"{NS}t"))
            continue
        raw = value_node.text
        if cell.attrib.get("t") == "s":
            raw = strings[int(raw)]
        cells[(row, col)] = raw
    return cells


def records_from(cells: dict[tuple[int, int], str], header_name: str) -> list[dict[str, str]]:
    header_row = next(row for (row, _col), value in cells.items() if value == header_name)
    headers = {col: value for (row, col), value in cells.items() if row == header_row}
    rows = sorted({row for (row, _col) in cells if row > header_row})
    records = []
    for row in rows:
        record = {headers[col]: cells.get((row, col), "") for col in headers}
        if any(str(value).strip() for value in record.values()):
            records.append(record)
    return records


def load_framework() -> tuple[list[dict], list[dict], list[dict]]:
    if not SOURCE.exists():
        raise FileNotFoundError(f"Missing workbook: {SOURCE}")
    with zipfile.ZipFile(SOURCE) as archive:
        targets = sheet_targets(archive)
        for name in ("BENCHMARK", "SITE INVENTORY", "THE LIST"):
            if name not in targets:
                raise KeyError(f"{SOURCE.name} has no sheet named {name}")
        benchmarks = records_from(load_sheet(archive, targets["BENCHMARK"]), "Case_ID")
        sites = records_from(load_sheet(archive, targets["SITE INVENTORY"]), "Site_ID")
        shortlist = records_from(load_sheet(archive, targets["THE LIST"]), "Site_ID")
    return benchmarks, sites, shortlist


def find_areas(text: str) -> list[float]:
    found = re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*m(?:2|²)\b", text, flags=re.IGNORECASE)
    return [float(value.replace(",", "")) for value in found]


def products(terms, qty, rates) -> float:
    total = 0.0
    for key, rate_key in terms:
        total += float(qty[key]) * float(rates[rate_key])
    return total


def with_derived(qty: dict, rates: dict) -> dict:
    derived = dict(qty)
    depth = float(rates["depth"])
    derived["basin_m2"] = 0.0 if depth == 0 else float(qty["surface_m3"]) / depth
    derived["grading_m2"] = derived["basin_m2"] * float(rates["grade_mult"])
    return derived


def contingency_rate(tier: str, rates: dict) -> float:
    if tier == "Low":
        return float(rates["cont_low"])
    if tier == "High":
        return float(rates["cont_high"])
    return float(rates["cont_default"])


def evaluate_case(qty: dict, tier: str, rates: dict) -> dict:
    """Same arithmetic the benchmark sheet formulas use. For the terminal summary."""
    derived = with_derived(qty, rates)
    out = dict(derived)
    for key, _header, terms in EQUIP_LINES:
        out[key] = products(terms, derived, rates)
    out["equipment"] = sum(out[key] for key, _header, _terms in EQUIP_LINES)
    hours = 0.0
    for key, rate_key in HOUR_TERMS:
        hours += float(derived[key]) if rate_key is None else float(derived[key]) * float(rates[rate_key])
    out["general_hours"] = hours
    crew = float(derived["crew_n"])
    out["hours_per_ee"] = 0.0 if crew == 0 else hours / crew
    out["direct_labor"] = hours * float(rates["labor"])
    for key, _header, terms in SPEC_LINES:
        out[key] = products(terms, derived, rates)
    out["specialty_h"] = sum(out[key] for key, _header, _terms in SPEC_LINES)
    tk_terms = [(key, rate + "_TK") for _line, _header, terms in SPEC_LINES for key, rate in terms]
    out["specialty_tk"] = products(tk_terms, derived, rates)
    dob = {1: rates["FEE_DOB1"], 2: rates["FEE_DOB2"], 3: rates["FEE_DOB3"]}.get(int(derived["dob_code"]), 0)
    out["fee_dob"] = float(dob)
    out["fee_parks"] = float(derived["parks_flag"]) * float(rates["FEE_PARKS"])
    out["fee_dep"] = float(derived["dep_flag"]) * float(rates["FEE_DEP"])
    out["fee_backflow"] = float(derived["backflow_n"]) * float(rates["FEE_BACKFLOW"])
    out["permits"] = out["fee_dob"] + out["fee_parks"] + out["fee_dep"] + out["fee_backflow"]
    out["burden"] = out["direct_labor"] * float(rates["burden"])
    liability_base = out["equipment"] + out["direct_labor"] + out["specialty_h"]
    out["liability"] = max(float(rates["liab_min"]), float(rates["liab_pct"]) * liability_base)
    out["freight"] = out["equipment"] * float(rates["freight"])
    day_hours = float(rates["day_hours"])
    out["crew_days"] = 0.0 if crew == 0 or day_hours == 0 else hours / (crew * day_hours)
    out["mobilization"] = float(rates["mob_base"]) + float(rates["mob_day"]) * out["crew_days"]
    out["haul"] = float(derived["ex_cy"]) * float(rates["haul"])
    out["contingency_pct"] = contingency_rate(tier, rates)
    out["hybrid_direct"] = sum(out[key] for key in HYBRID_DIRECT_KEYS)
    out["hybrid_contingency"] = out["hybrid_direct"] * out["contingency_pct"]
    out["hybrid_total"] = out["hybrid_direct"] + out["hybrid_contingency"]
    out["tk_labor"] = hours * float(rates["tk_rate"])
    factor = float(rates["tk_factor"])
    out["tk_direct"] = (
        out["equipment"] * factor
        + out["tk_labor"]
        + out["specialty_tk"]
        + out["permits"]
        + out["freight"] * factor
        + out["haul"]
    )
    out["tk_ohp"] = out["tk_direct"] * float(rates["ohp"])
    out["tk_contingency"] = (out["tk_direct"] + out["tk_ohp"]) * out["contingency_pct"]
    out["turnkey_total"] = out["tk_direct"] + out["tk_ohp"] + out["tk_contingency"]
    out["recommended"] = min(out["hybrid_total"], out["turnkey_total"])
    out["cheaper_is_hybrid"] = out["hybrid_total"] <= out["turnkey_total"]
    out["maint_labor"] = float(derived["maint_hours"]) * float(rates["labor"])
    out["maint_parts"] = (
        float(derived["filter_kits"]) * float(rates["PART_FILTER"])
        + float(derived["pump_services"]) * float(rates["PART_PUMP"])
        + float(derived["vacuum_events"]) * float(rates["PART_VACUUM"])
        + float(derived["replenish_cy"]) * float(rates["MAT_MULCH"])
    )
    out["maint_annual"] = out["maint_labor"] + out["maint_parts"]
    return out


def scale_case(bench: dict, ratio: float, rates: dict) -> dict:
    """Site scaling, including permit, mobilization, liability, and maintenance floors."""
    equip = bench["equipment"] * ratio
    hours = bench["general_hours"] * ratio
    labor = hours * float(rates["labor"])
    spec_h = bench["specialty_h"] * ratio
    spec_tk = bench["specialty_tk"] * ratio
    fee_dob = bench["fee_dob"] * ratio
    fee_parks = bench["fee_parks"] * ratio
    fee_dep = bench["fee_dep"] * ratio
    fee_backflow = bench["fee_backflow"] * ratio
    raw_permits = fee_dob + fee_parks + fee_dep + fee_backflow
    permit_floor = max(0.0, float(rates["min_permit"]) - raw_permits)
    permits = raw_permits + permit_floor
    burden = labor * float(rates["burden"])
    liability = max(float(rates["liab_min"]), float(rates["liab_pct"]) * (equip + labor + spec_h))
    freight = equip * float(rates["freight"])
    crew = float(bench["crew_n"])
    day_hours = float(rates["day_hours"])
    crew_days = 0.0 if crew == 0 or day_hours == 0 else hours / (crew * day_hours)
    mob_raw = float(rates["mob_base"]) * ratio + float(rates["mob_day"]) * crew_days
    mobilization = max(float(rates["min_mob"]), mob_raw)
    haul = bench["haul"] * ratio
    pct = bench["contingency_pct"]
    hybrid_direct = equip + labor + spec_h + permits + burden + liability + freight + mobilization + haul
    hybrid = hybrid_direct * (1 + pct)
    factor = float(rates["tk_factor"])
    tk_labor = hours * float(rates["tk_rate"])
    tk_direct = equip * factor + tk_labor + spec_tk + permits + freight * factor + haul
    turnkey = tk_direct * (1 + float(rates["ohp"])) * (1 + pct)
    recommended = min(hybrid, turnkey)
    annual = max(float(rates["min_maint"]), bench["maint_annual"] * ratio)
    years = float(rates["years"])
    escalation = float(rates["esc"])
    if escalation == 0:
        maint_5 = annual * years
    else:
        maint_5 = annual * (((1 + escalation) ** years) - 1) / escalation
    return {
        "hybrid_total": hybrid,
        "turnkey_total": turnkey,
        "recommended": recommended,
        "cheaper_is_hybrid": hybrid <= turnkey,
        "annual": annual,
        "maint_5": maint_5,
        "tco": recommended + maint_5,
        "hours": hours,
    }


def money(value: float) -> str:
    return f"${value:,.0f}"


def prepare_cases(benchmarks: list[dict]) -> list[dict]:
    by_id = {row["Case_ID"].strip(): row for row in benchmarks}
    profiles = {case["id"]: case for case in CASES}
    missing = [case_id for case_id in by_id if case_id not in profiles]
    extra = [case_id for case_id in profiles if case_id not in by_id]
    if missing or extra:
        raise SystemExit(f"Case list does not match BENCHMARK. Missing {missing}. Extra {extra}.")
    prepared = []
    for case in CASES:
        source = by_id[case["id"]]
        blob = " ".join(
            source.get(field, "")
            for field in (
                "Description",
                "Results_and_Benefits",
                "Implementation_Requirements",
                "Maintenance",
            )
        )
        for phrase in case["checks"]:
            if phrase.casefold() not in blob.casefold():
                raise SystemExit(f"{case['id']} no longer contains {phrase!r}. Update the quantity profile.")
        description = source.get("Description", "")
        results = source.get("Results_and_Benefits", "")
        recorded = find_areas(description) or find_areas(results)
        if recorded:
            area = recorded[0]
            where = "Description" if find_areas(description) else "Results_and_Benefits"
            basis = f"Recorded in {where} ({area:g} m²)."
        else:
            if case["estimated_area"] is None:
                raise SystemExit(f"{case['id']} has no recorded m² and no planning area.")
            area = float(case["estimated_area"])
            basis = case["area_note"]
        prepared.append(
            {
                **case,
                "source": source,
                "area": area,
                "area_basis": basis,
                "area_is_estimated": not bool(recorded),
            }
        )
    return prepared


def rank_one_matches(sites: list[dict], shortlist: list[dict], case_ids: set[str]) -> list[dict]:
    wanted = []
    for site in sites:
        site_id = site.get("Site_ID", "").strip()
        if not site_id:
            continue
        matches = [
            row
            for row in shortlist
            if row.get("Site_ID", "").strip() == site_id and str(row.get("Shortlist_Rank", "")).strip() == "1"
        ]
        if len(matches) != 1:
            raise SystemExit(f"{site_id} should have exactly one Shortlist_Rank 1 row, found {len(matches)}.")
        case_id = matches[0].get("Case_ID", "").strip()
        if case_id not in case_ids:
            raise SystemExit(f"{site_id} rank 1 case {case_id} is not on BENCHMARK.")
        try:
            area = float(site["Site_Area_m2"])
        except (KeyError, TypeError, ValueError) as error:
            raise SystemExit(f"{site_id} is missing Site_Area_m2") from error
        space = site.get("Available_Space", "").strip() or "Unknown"
        hub = site.get("Cloudburst_Status", "").strip()
        if hub not in {"Inside", "Outside"}:
            raise SystemExit(f"{site_id} Cloudburst_Status must be Inside or Outside, got {hub!r}.")
        wanted.append(
            {
                "site_id": site_id,
                "name": site.get("Site_Name", "").strip(),
                "typology": site.get("Site_Typology", "").strip(),
                "address": site.get("Address", "").strip(),
                "area": area,
                "available_space": space,
                "hub": hub,
                "case_id": case_id,
                "intervention": matches[0].get("Recommended_Intervention", "").strip(),
            }
        )
    if len(wanted) != 7:
        raise SystemExit(f"Expected 7 inventory sites, found {len(wanted)}.")
    return wanted


# G1 stays on rank-1 CG01 and shows CG02 beside it. G2–G4 override VL02 with CG02.
# CG02's area is a 100 m² works footprint, so the scaled figure is garden-wide retrofit
# intensity. The unscaled CG02 capital is one two-tank package.
GARDEN_SCOPE = {
    "G1": {
        "planning": None,
        "alt": "CG02",
        "note": (
            "Comparison only. Planning case stays CG01, the rank-1 full garden build "
            "(beds, shade, 1,500 gallons). CG02 is the retrofit beside it: G1 is already an active garden. "
            "CG02's area is a 100 m² works footprint, so the scaled retrofit is garden-wide intensity, not one package. "
            "Use the unscaled alternate capital for a single two-tank rehab. Switch the yellow Benchmark case to CG02 to put the retrofit in the portfolio."
        ),
    },
    "G2": {
        "planning": "CG02",
        "alt": "VL02",
        "note": (
            "Override. Rank 1 is VL02, a temporary park on vacant land. G2 is an active community garden, "
            "so the planning case is CG02, a garden rainwater-harvesting retrofit. "
            "The alternate columns keep the VL02 cost. CG02's 100 m² area is a works footprint, so the scaled planning total is garden-wide intensity. "
            "The CG02 one-package column is the benchmark total before any area scaling."
        ),
    },
    "G3": {
        "planning": "CG02",
        "alt": "VL02",
        "note": (
            "Override. Rank 1 is VL02, a vacant-land temporary park. G3 is an active garden, so the planning case is CG02. "
            "Use it only if a shade roof or other catchment is confirmed; that is not yet verified. "
            "The alternate columns keep the VL02 cost. The scaled CG02 total follows the 100 m² works area, not a single tank package."
        ),
    },
    "G4": {
        "planning": "CG02",
        "alt": "VL02",
        "note": (
            "Override. Rank 1 is VL02. G4 is an active garden, and the benchmark text calls out CG02 for G4 in particular. "
            "Planning case is the garden retrofit. Alternate columns keep the VL02 cost. "
            "Scaled dollars follow CG02's 100 m² works area."
        ),
    },
}


def apply_garden_scope(sites: list[dict], case_ids: set[str]) -> None:
    for site in sites:
        site["rank_case"] = site["case_id"]
        spec = GARDEN_SCOPE.get(site["site_id"])
        if spec is None:
            site["alt_case"] = ""
            site["scope_note"] = "Rank 1 kept. Not an active community garden, so there is no CG02 retrofit comparison."
            continue
        planning = spec["planning"]
        alternate = spec["alt"]
        if planning is not None:
            if planning not in case_ids:
                raise SystemExit(f"{site['site_id']} planning case {planning} is not on BENCHMARK.")
            site["case_id"] = planning
        if alternate not in case_ids:
            raise SystemExit(f"{site['site_id']} alternate case {alternate} is not on BENCHMARK.")
        site["alt_case"] = alternate
        site["scope_note"] = spec["note"]


def usable_factor(space: str, rates: dict) -> float:
    if space == "Limited":
        return float(rates["limited"])
    if space == "Moderate":
        return float(rates["moderate"])
    if space in {"Full", "Open", "Full/Open"}:
        return float(rates["full"])
    return float(rates["unknown"])


def apply_font(cell, font):
    cell.font = font
    cell.alignment = LEFT


def style_header(cell):
    cell.fill = HEADER_FILL
    cell.font = HEADER_FONT
    cell.alignment = CENTER
    cell.border = THIN


def style_input(cell, fmt=None):
    cell.fill = INPUT_FILL
    cell.font = LABEL_FONT
    cell.alignment = LEFT
    cell.border = THIN
    if fmt:
        cell.number_format = fmt


def style_formula(cell, fmt=None, fill=None):
    cell.font = LABEL_FONT
    cell.alignment = LEFT
    cell.border = THIN
    if fmt:
        cell.number_format = fmt
    if fill is not None:
        cell.fill = fill


def write_assumptions(wb: Workbook) -> dict[str, str]:
    ws = wb.active
    ws.title = ASM
    refs: dict[str, str] = {}

    ws.merge_cells("A1:F1")
    ws["A1"] = "Brownsville cost model — assumptions and 2026 NYC rates"
    ws["A1"].font = TITLE_FONT
    ws.merge_cells("A2:F2")
    ws["A2"] = (
        f"Generated {date.today().isoformat()} from Master Framework.xlsx (BENCHMARK, SITE INVENTORY, THE LIST). "
        "This file does not write back to that workbook. Yellow cells are inputs. Every total on the other sheets "
        "is a formula, so editing a rate here recalculates the benchmark cases and all seven sites."
    )
    ws["A2"].font = NOTE_FONT
    ws["A2"].alignment = WRAP
    ws.row_dimensions[2].height = 36

    ws.merge_cells("A4:F4")
    ws["A4"] = "How the two delivery prices work"
    ws["A4"].font = SECTION_FONT
    ws["A4"].fill = SECTION_FILL
    ws.merge_cells("A5:F5")
    ws["A5"] = (
        "Hybrid buys materials at the unit prices below, pays a general crew at the direct labor rate, "
        "adds payroll burden and liability, hires specialty trades at the hybrid subcontract rates, and "
        "pays permits, freight, haul, mobilization, and design contingency as separate lines. "
        "Full turnkey prices the same quantities at the contractor hourly rate and the turnkey subcontract "
        "rates, then adds contractor overhead and profit. Turnkey does not add payroll burden, liability, "
        "or owner mobilization on top of that, because those sit inside the contractor rate and OH&P. "
        "The recommended capital is whichever total is lower. Case-study volunteer labor is priced as paid "
        "crew so the estimate does not depend on free labor."
    )
    ws["A5"].alignment = WRAP
    ws["A5"].font = LABEL_FONT
    ws.row_dimensions[5].height = 62

    cursor = 7

    def section(title: str) -> None:
        nonlocal cursor
        ws.merge_cells(start_row=cursor, start_column=1, end_row=cursor, end_column=6)
        cell = ws.cell(cursor, 1, title)
        cell.font = SECTION_FONT
        cell.fill = SECTION_FILL
        cursor += 1

    def scalar(key: str, label: str, unit: str, value, note: str, fmt: str) -> None:
        nonlocal cursor
        ws.cell(cursor, 1, label).font = LABEL_FONT
        ws.cell(cursor, 1).alignment = LEFT
        ws.cell(cursor, 2, unit).font = NOTE_FONT
        cell = ws.cell(cursor, 3, value)
        style_input(cell, fmt)
        ws.cell(cursor, 4, note).font = NOTE_FONT
        ws.cell(cursor, 4).alignment = WRAP
        refs[key] = f"'{ASM}'!$C${cursor}"
        cursor += 1

    section("Labor, contractor, and overhead rates")
    scalar("labor", "Direct labor rate", "$/hour", 30, "Wage only. Payroll burden is the next block, not included here.", USD2)
    scalar("tk_rate", "Turnkey blended labor rate", "$/hour", 95, "Loaded contractor rate for general installation. Do not also add payroll burden.", USD2)
    scalar("ohp", "Turnkey overhead and profit", "% of turnkey direct", 0.16, "Replaces owner-side burden, liability, and mobilization on the turnkey price.", PCT)
    scalar("tk_factor", "Turnkey material factor", "multiplier", 1, "1.00 buys materials at the same unit prices. Lower it only if a contractor discount is real.", "0.00")
    scalar("burden", "Payroll burden", "% of direct labor", 0.32, "Employer FICA, unemployment, NY disability and paid family leave, and workers' compensation.", PCT)
    scalar("liab_pct", "Liability insurance rate", "% of equipment + labor + specialty", 0.025, "Commercial general liability on the hybrid delivery. The minimum below still applies.", PCT)
    scalar("liab_min", "Liability minimum", "$/project", 450, "Floor so a very small hybrid job still carries a policy rider.", USD)
    scalar("freight", "Freight and delivery", "% of equipment", 0.08, "NYC delivery of tanks, soil, stone, and plants.", PCT)
    scalar("mob_base", "Mobilization base", "$/project", 1200, "Full-project staging, toilets, fencing, and move-in. On a Brownsville site this base is multiplied by that estimate's area ratio before the minimum is applied. Hybrid only; turnkey OH&P covers mobilization.", USD)
    scalar("mob_day", "Mobilization per crew-day", "$/crew-day", 280, "Daily staging and traffic control added to the base.", USD)
    scalar("day_hours", "Hours per crew-day", "hours", 8, "Used to turn total hours and crew size into crew-days.", INT)
    scalar("haul", "Debris haul-away", "$/cubic yard", 95, "Spoil the paving or storage subcontract does not already include.", USD)
    scalar("cont_low", "Design contingency, low", "%", 0.10, "Rehab and community-scale work. Benchmark rows tagged Low use this cell.", PCT)
    scalar("cont_default", "Design contingency, default", "%", 0.12, "Typical garden and park work. Rows tagged Default use this cell.", PCT)
    scalar("cont_high", "Design contingency, high", "%", 0.15, "Underground storage, contaminated soil, and civic drainage. Rows tagged High use this cell.", PCT)
    scalar("min_permit", "Minimum permits when scaling", "$/site", 450, "Scaled sites never drop below this filing allowance.", USD)
    scalar("min_mob", "Minimum mobilization when scaling", "$/site", 600, "Applied after the base has been scaled by the area ratio. Stops a small site from paying a full-project move-in, and from paying nothing.", USD)
    scalar("min_maint", "Minimum annual maintenance when scaling", "$/year", 300, "Floor on the scaled annual maintenance total.", USD)
    scalar("esc", "Maintenance escalation", "% per year", 0.03, "Used only in the five-year maintenance sum.", PCT)
    scalar("years", "Analysis horizon", "years", 5, "Five-year total cost of ownership adds this many years of escalated maintenance to capital.", INT)
    scalar("depth", "Surface-basin depth", "meters", 0.40, "Bellamyplein-style surface storage area = recorded surface m³ ÷ this depth.", "0.00")
    scalar("grade_mult", "Basin grading multiplier", "× basin area", 1.50, "Extra graded area around the sunken basin for slopes and edges.", "0.00")

    cursor += 1
    section("Usable footprint factors")
    ws.merge_cells(start_row=cursor, start_column=1, end_row=cursor, end_column=6)
    ws.cell(
        cursor,
        1,
        "Applied to Brownsville sites only. Unadjusted estimate = benchmark cost × (site m² ÷ benchmark m²). "
        "Adjusted estimate multiplies that ratio by the factor for Available_Space. R2 is Unknown in the inventory.",
    ).font = NOTE_FONT
    ws.cell(cursor, 1).alignment = WRAP
    ws.row_dimensions[cursor].height = 32
    cursor += 1
    scalar("limited", "Limited", "share of site", 0.25, "Available_Space = Limited. G2, G3, and G4.", PCT)
    scalar("moderate", "Moderate", "share of site", 0.50, "Available_Space = Moderate. G1, P1, and R1.", PCT)
    scalar("full", "Full or open", "share of site", 0.75, "Available_Space = Full, Open, or Full/Open. None of the seven sites use this today.", PCT)
    scalar("unknown", "Unknown", "share of site", 0.50, "Available_Space = Unknown or any other text. R2 uses this cell.", PCT)

    cursor += 1
    section("Unit prices, subcontract rates, productivity, parts, and fees")
    ws.merge_cells(start_row=cursor, start_column=1, end_row=cursor, end_column=6)
    ws.cell(
        cursor,
        1,
        "Planning allowances for NYC delivery in 2026 dollars. They are not contractor bids and they are not "
        "published costs from Master Framework (those Reference_Cost cells say the estimate was pending). "
        "Hybrid and turnkey subcontract columns differ where a general contractor can self-perform civil work cheaper than a small subcontract. Licensed plumbing barely changes.",
    ).font = NOTE_FONT
    ws.cell(cursor, 1).alignment = WRAP
    ws.row_dimensions[cursor].height = 32
    cursor += 1

    headers = ["Item ID", "Item", "Unit", "Unit price", "Turnkey unit price", "Notes"]
    for col, header in enumerate(headers, start=1):
        style_header(ws.cell(cursor, col, header))
    header_row = cursor
    cursor += 1

    catalog = [
        ("section", "Equipment materials"),
        ("MAT_GAL", "Cistern storage", "gallon", 2.40, None, "Poly tank materials. Kits and diverters are priced per system, not per gallon."),
        ("MAT_TANKKIT", "Tank fitting kit", "system", 240, None, "Spigot, overflow, screen, and a level pad."),
        ("MAT_FLUSH", "First-flush diverter", "system", 95, None, "One per harvesting system."),
        ("MAT_GUTTER", "Gutter and downspout", "linear foot", 22, None, "Aluminum materials."),
        ("MAT_SHADE", "Shade structure kit", "each", 4800, None, "Timber pergola or shade frame, materials only."),
        ("MAT_BED", "Raised bed, about 4×8 ft", "each", 240, None, "Cedar or composite lumber."),
        ("MAT_SOIL", "Imported growing soil", "cubic yard", 95, None, "Delivered in NYC."),
        ("MAT_MULCH", "Mulch", "cubic yard", 62, None, "Delivered in NYC. Also used for annual replenishment."),
        ("MAT_SIP", "Sub-irrigated planter kit", "each", 720, None, "Tank, reservoir, pipe, and soil for roughly 40–80 gallons."),
        ("MAT_PAVER", "Permeable paver materials", "m²", 155, None, "Pavers, bedding, and open-graded base. Install is a subcontract."),
        ("MAT_POROUS", "Porous pavement materials", "m²", 85, None, "Porous asphalt or concrete materials."),
        ("MAT_GRID", "Permeable grid and aggregate", "m²", 55, None, "Recycled polypropylene grid and stone."),
        ("MAT_RG", "Rain-garden media", "m²", 110, None, "Bioretention soil, stone, and mulch for a shallow profile."),
        ("MAT_BIOSWALE", "Bioswale materials beyond plants", "m²", 140, None, "Inlet stone and curb hardware. A garden-edge bioswale, not a full DEP roadway bioswale."),
        ("MAT_PLANT", "Plants", "m²", 55, None, "Perennials, grasses, or meadow plugs."),
        ("MAT_PIPE", "Underdrain", "linear foot", 32, None, "Perforated pipe and fittings."),
        ("MAT_BARRIER", "Engineered growing media over a cap", "m²", 135, None, "Media on a protective barrier. Plants are priced separately."),
        ("MAT_TREE", "Tree, about 2.5 inch caliper", "each", 680, None, "Tree, stakes, and amendment."),
        ("MAT_TRENCH", "In-park tree-trench materials", "each", 3200, None, "Drain, stone, and soil. Not an NYC right-of-way DEP bioswale."),
        ("MAT_PRECAST", "Precast or modular underground storage", "m³", 1100, None, "Chamber or vault materials."),
        ("MAT_STONE", "Open-graded stone storage", "m³", 75, None, "Infiltration stone, materials only."),
        ("MAT_PUMP", "Pump, filter, and irrigation kit", "each", 2800, None, "Includes a controller. Electrical hookup is a subcontract."),
        ("MAT_SENSOR", "Sensor and actuated-valve kit", "each", 1150, None, "No benchmark case describes smart controls. Quantity is zero until you enter one."),
        ("MAT_FURN", "Outdoor furniture set", "set", 2400, None, "Tables and benches."),
        ("MAT_SEAT", "Seat or bench", "each", 950, None, "Integrated or freestanding."),
        ("MAT_PLANTER", "Stormwater planter materials", "each", 1800, None, "Shell, media, and drains. Plants are extra if you also enter planting area."),
        ("MAT_BACKFLOW", "Backflow prevention device", "each", 750, None, "Device only. The filing fee and the plumber are separate."),
        ("MAT_BASIN", "Sunken-basin surface finish", "m²", 240, None, "Hardscape for floodable public space."),
        ("section", "Specialty subcontract rates"),
        ("SUB_PLUMB", "Licensed plumbing, per harvesting system", "system", 1800, 1700, "Overflow, winter drain, and tank connections. Backflow devices are a separate material line."),
        ("SUB_PAVE", "Permeable paver install", "m²", 185, 145, "Excavation, base, and laying. Turnkey is self-perform."),
        ("SUB_POROUS", "Porous pavement install", "m²", 140, 105, "Install only. Vacuum sweeping is maintenance."),
        ("SUB_ELEC", "Electrical hookup, per pump", "each", 2200, 1900, "Circuit for a pump or controller."),
        ("SUB_SENSOR", "Sensor or valve hookup", "each", 600, 500, "Only matters if you enter a sensor quantity."),
        ("SUB_PRECAST", "Underground storage install", "m³", 900, 740, "Excavation, crane, bedding, and backfill for precast or modular storage."),
        ("SUB_STONE", "Stone storage install", "m³", 150, 115, "Excavation and placement of an infiltration bed."),
        ("SUB_TRENCH", "In-park tree-trench install", "each", 4500, 3600, "Excavation and placement. Materials are separate."),
        ("SUB_GRADE", "Civil grading", "m²", 70, 55, "Used for the sunken-basin grading area."),
        ("SUB_BASIN", "Basin finish install", "m²", 160, 125, "Place the hardscape finish. Materials are separate."),
        ("SUB_BIOSWALE", "Bioswale install", "m²", 240, 190, "Curb cut, excavation, and placement for a garden-edge bioswale."),
        ("section", "General-crew productivity"),
        ("HR_BED", "Raised bed", "hours each", 3.5, None, "Assemble, fill, and set."),
        ("HR_SYSTEM", "Harvesting system", "hours each", 14, None, "Set the tank, kit, and diverter. Plumbing subcontract is extra."),
        ("HR_GUTTER", "Gutter", "hours per foot", 0.18, None, "Hang and connect."),
        ("HR_SHADE", "Shade structure", "hours each", 28, None, "Crew assembly of a kit."),
        ("HR_SIP", "Sub-irrigated planter", "hours each", 10, None, "Build, plumb the reservoir, and fill."),
        ("HR_PLANT", "Planting and rain-garden finish", "hours per m²", 0.40, None, "Hand work after media is on site."),
        ("HR_FURN", "Furniture set", "hours each", 8, None, "Place and anchor."),
        ("HR_TREE", "Tree, crew assist", "hours each", 3.5, None, "Planting when a trench subcontract is not doing the hole."),
        ("HR_SEAT", "Seat", "hours each", 3, None, "Place and anchor."),
        ("HR_PLANTER", "Stormwater planter", "hours each", 6, None, "Set and plant. Heavy install is not included."),
        ("HR_GRID", "Permeable grid", "hours per m²", 0.45, None, "Community-scale path install."),
        ("HR_PAVE_FINISH", "Paver edges and protection", "hours per m²", 0.08, None, "Crew assist. The paving subcontract does the body of the work."),
        ("HR_POROUS_FINISH", "Porous pavement crew assist", "hours per m²", 0.05, None, "Protection and edges."),
        ("HR_SENSOR", "Sensor install assist", "hours each", 2, None, "Crew time next to the electrical subcontract."),
        ("section", "Annual maintenance parts"),
        ("PART_FILTER", "Filter and screen kit", "kit", 65, None, "One cleaning kit per occurrence you enter on the benchmark row."),
        ("PART_PUMP", "Pump and controller service", "visit", 450, None, "Parts and a service call."),
        ("PART_VACUUM", "Porous-surface vacuum sweep", "visit", 950, None, "Contractor sweep. Labor hours are still the inspection crew."),
        ("section", "NYC filing allowances"),
        ("FEE_DOB1", "DOB / building filing, simple", "project", 350, None, "DOB class 1. Above-ground garden work with no structural filing."),
        ("FEE_DOB2", "DOB / site-work filing", "project", 1200, None, "DOB class 2. Grading, paving, or a site connection."),
        ("FEE_DOB3", "DOB / structural or tank filing", "project", 2800, None, "DOB class 3. Underground storage or a water square."),
        ("FEE_PARKS", "Parks or GreenThumb review", "project", 500, None, "Charged when the Parks flag on the benchmark row is 1."),
        ("FEE_DEP", "DEP stormwater / site-plan review", "project", 750, None, "Charged when the DEP flag is 1."),
        ("FEE_BACKFLOW", "Backflow filing", "device", 420, None, "Per device. The device itself is an equipment line."),
    ]

    for item in catalog:
        if item[0] == "section":
            ws.merge_cells(start_row=cursor, start_column=1, end_row=cursor, end_column=6)
            cell = ws.cell(cursor, 1, item[1])
            cell.font = BOLD
            cell.fill = SECTION_FILL
            cursor += 1
            continue
        item_id, label, unit, price, turnkey, note = item
        ws.cell(cursor, 1, item_id).font = Font(name="Consolas", size=9)
        ws.cell(cursor, 2, label).font = LABEL_FONT
        ws.cell(cursor, 3, unit).font = NOTE_FONT
        price_cell = ws.cell(cursor, 4, price)
        style_input(price_cell, USD2)
        refs[item_id] = f"'{ASM}'!$D${cursor}"
        if turnkey is not None:
            tk_cell = ws.cell(cursor, 5, turnkey)
            style_input(tk_cell, USD2)
            refs[item_id + "_TK"] = f"'{ASM}'!$E${cursor}"
        ws.cell(cursor, 6, note).font = NOTE_FONT
        ws.cell(cursor, 6).alignment = WRAP
        ws.row_dimensions[cursor].height = 30
        cursor += 1

    ws.auto_filter.ref = f"A{header_row}:F{cursor - 1}"
    ws.freeze_panes = "A8"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.page_setup.paperSize = ws.PAPERSIZE_TABLOID
    ws.sheet_properties.tabColor = "1F4E46"
    ws.oddFooter.left.text = "Planning allowances · 2026 NYC · Not a bid"
    ws.oddFooter.right.text = "Page &P of &N"
    widths = {"A": 28, "B": 52, "C": 24, "D": 46, "E": 22, "F": 78}
    for letter, width in widths.items():
        ws.column_dimensions[letter].width = width
    ws.row_dimensions[1].height = 24
    ws.auto_filter.ref = None
    ws.print_title_rows = "1:2"
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 110
    return refs


def product_formula(terms, cols, row, refs) -> str:
    parts = [f"{cols[key]}{row}*{refs[rate]}" for key, rate in terms]
    return "=" + "+".join(parts) if parts else "=0"


def write_benchmark(wb: Workbook, cases: list[dict], refs: dict[str, str]) -> tuple[dict[str, str], int, int]:
    ws = wb.create_sheet(BENCH)
    ws.sheet_properties.tabColor = "3D7A6A"
    ws.merge_cells("A1:F1")
    ws["A1"] = "Benchmark cost breakdown"
    ws["A1"].font = TITLE_FONT
    ws.merge_cells("A2:L2")
    ws["A2"] = (
        "One row per BENCHMARK case. Yellow cells are quantities and switches. White cells are formulas that read "
        "Assumptions & Rates. Hybrid is a paid crew plus specialty subs and itemized NYC overhead. Full turnkey is a "
        "contractor price. Recommended capital is the lower of the two. These reference projects are not a package — do not add the rows."
    )
    ws["A2"].font = NOTE_FONT
    ws["A2"].alignment = WRAP
    ws.row_dimensions[2].height = 34
    ws.merge_cells("A3:L3")
    ws["A3"] = (
        "Where the case text gives m², that figure is the area. Where it does not, the area cell is a planning allowance "
        "and the Area basis column says so. Gutter lengths, soil volumes, and split areas that the text does not count are yellow so you can replace them."
    )
    ws["A3"].font = NOTE_FONT
    ws["A3"].alignment = WRAP
    ws.row_dimensions[3].height = 30

    headers = [
        ("case_id", "Case ID", 12),
        ("project", "Project", 32),
        ("location", "Location", 28),
        ("typology", "Site typology", 18),
        ("intervention", "Intervention", 36),
        ("reference_cost", "Reference cost in source", 28),
        ("area_m2", "Area m²", 12),
        ("area_basis", "Area basis", 36),
        ("tier", "Contingency tier", 16),
        ("qty_note", "What was counted", 42),
        ("gal", "Storage gal", 12),
        ("systems", "RWH systems", 12),
        ("gutter_lf", "Gutter ft", 12),
        ("shade_n", "Shade structures", 14),
        ("beds", "Raised beds", 12),
        ("soil_cy", "Soil CY", 12),
        ("mulch_cy", "Mulch CY", 12),
        ("sip_n", "Sub-irrigated planters", 16),
        ("paver_m2", "Permeable pavers m²", 16),
        ("rg_m2", "Rain garden m²", 14),
        ("bioswale_m2", "Bioswale m²", 12),
        ("plant_m2", "Other planting m²", 16),
        ("trees", "Trees", 10),
        ("trenches", "Tree trenches", 14),
        ("porous_m2", "Porous pavement m²", 16),
        ("precast_m3", "Precast storage m³", 16),
        ("stone_m3", "Stone storage m³", 14),
        ("pumps", "Pump kits", 12),
        ("sensors", "Sensor kits", 12),
        ("furniture", "Furniture sets", 14),
        ("barrier_m2", "Engineered media m²", 16),
        ("grid_m2", "Permeable grid m²", 16),
        ("seats", "Seats", 10),
        ("planters", "Stormwater planters", 16),
        ("pipe_lf", "Underdrain ft", 14),
        ("surface_m3", "Surface storage m³", 16),
        ("ex_cy", "Spoil haul CY", 14),
        ("prep_hours", "Prep hours", 12),
        ("crew_n", "Crew size", 12),
        ("dob_code", "DOB class 1-3", 14),
        ("parks_flag", "Parks review 0/1", 14),
        ("dep_flag", "DEP review 0/1", 14),
        ("backflow_n", "Backflow devices", 14),
        ("maint_hours", "Maint hours / yr", 14),
        ("filter_kits", "Filter kits / yr", 14),
        ("pump_services", "Pump services / yr", 16),
        ("vacuum_events", "Vacuum sweeps / yr", 16),
        ("replenish_cy", "Mulch replenish CY / yr", 18),
        ("basin_m2", "Basin area m²", 14),
        ("grading_m2", "Grading area m²", 14),
        ("contingency_pct", "Contingency %", 14),
    ]
    for key, _header, _width in EQUIP_LINES:
        headers.append((key, _header, 16))
    headers.extend(
        [
            ("equipment", "Equipment total $", 16),
            ("general_hours", "General labor hours", 16),
            ("hours_per_ee", "Hours per employee", 16),
            ("direct_labor", "Direct labor $", 14),
        ]
    )
    for key, header, _terms in SPEC_LINES:
        headers.append((key, header, 18))
    headers.extend(
        [
            ("specialty_h", "Specialty subcontracts $", 18),
            ("specialty_tk", "Turnkey specialty $", 16),
            ("fee_dob", "DOB filing $", 14),
            ("fee_parks", "Parks review $", 14),
            ("fee_dep", "DEP review $", 14),
            ("fee_backflow", "Backflow filing $", 16),
            ("permits", "Permits total $", 14),
            ("burden", "Payroll burden $", 16),
            ("liability", "Liability insurance $", 16),
            ("freight", "Freight $", 12),
            ("crew_days", "Crew-days", 12),
            ("mobilization", "Mobilization $", 14),
            ("haul", "Debris haul $", 14),
            ("hybrid_direct", "Hybrid direct cost $", 18),
            ("hybrid_contingency", "Hybrid contingency $", 18),
            ("hybrid_total", "Hybrid total $", 16),
            ("tk_labor", "Turnkey labor $", 14),
            ("tk_direct", "Turnkey direct cost $", 18),
            ("tk_ohp", "Turnkey OH&P $", 14),
            ("tk_contingency", "Turnkey contingency $", 18),
            ("turnkey_total", "Turnkey total $", 16),
            ("cheaper", "Cheaper delivery", 42),
            ("recommended", "Recommended capital $", 18),
            ("delta", "Savings vs higher option $", 18),
            ("cost_m2", "Recommended $ / m²", 16),
            ("cost_m2_hybrid", "Hybrid $ / m²", 14),
            ("cost_m2_turnkey", "Turnkey $ / m²", 14),
            ("maint_labor", "Maint labor $ / yr", 16),
            ("maint_parts", "Maint parts $ / yr", 16),
            ("maint_annual", "Annual maintenance $", 18),
            ("maint_5yr", "5-year maintenance $", 18),
            ("description", "Description", 40),
            ("results", "Results and benefits", 40),
            ("implementation", "Implementation requirements", 40),
            ("maintenance", "Maintenance (source text)", 40),
        ]
    )

    header_row = 5
    cols = {}
    for index, (key, header, width) in enumerate(headers, start=1):
        cell = ws.cell(header_row, index, header)
        style_header(cell)
        cols[key] = get_column_letter(index)
        ws.column_dimensions[cols[key]].width = width
    ws.row_dimensions[header_row].height = 36
    ws.auto_filter.ref = f"A{header_row}:{get_column_letter(len(headers))}{header_row + len(cases)}"
    ws.freeze_panes = "C6"
    ws.auto_filter.ref = f"A{header_row}:{get_column_letter(len(headers))}{header_row + len(cases)}"

    input_keys = set(QTY_KEYS) | {"area_m2", "tier"}
    money_keys = {
        key
        for key, _header, _width in headers
        if key
        not in input_keys
        | {
            "case_id",
            "project",
            "location",
            "typology",
            "intervention",
            "reference_cost",
            "area_basis",
            "qty_note",
            "basin_m2",
            "grading_m2",
            "contingency_pct",
            "general_hours",
            "hours_per_ee",
            "crew_days",
            "cheaper",
            "description",
            "results",
            "implementation",
            "maintenance",
            "cost_m2",
            "cost_m2_hybrid",
            "cost_m2_turnkey",
        }
    }
    # equipment line keys and the rest of the dollar columns are already matched by name patterns below
    dollar_names = {
        "equip_cisterns",
        "equip_kits",
        "equip_gutters",
        "equip_shade",
        "equip_beds",
        "equip_soil",
        "equip_sip",
        "equip_pave",
        "equip_green",
        "equip_trees",
        "equip_vault",
        "equip_pumps",
        "equip_sensors",
        "equip_furn",
        "equip_backflow",
        "equip_basin",
        "equipment",
        "direct_labor",
        "specialty_h",
        "specialty_tk",
        "fee_dob",
        "fee_parks",
        "fee_dep",
        "fee_backflow",
        "permits",
        "burden",
        "liability",
        "freight",
        "mobilization",
        "haul",
        "hybrid_direct",
        "hybrid_contingency",
        "hybrid_total",
        "tk_labor",
        "tk_direct",
        "tk_ohp",
        "tk_contingency",
        "turnkey_total",
        "recommended",
        "delta",
        "maint_labor",
        "maint_parts",
        "maint_annual",
        "maint_5yr",
    }
    dollar_names.update(key for key, _header, _terms in SPEC_LINES)

    first_data = header_row + 1
    for offset, case in enumerate(cases):
        row = first_data + offset
        source = case["source"]
        values = {
            "case_id": case["id"],
            "project": source.get("Project_Name", ""),
            "location": source.get("Location", ""),
            "typology": source.get("Site_Typology", ""),
            "intervention": source.get("Intervention", ""),
            "reference_cost": source.get("Reference_Cost", ""),
            "area_m2": case["area"],
            "area_basis": case["area_basis"],
            "tier": case["tier"],
            "qty_note": case["qty_note"],
            "description": source.get("Description", ""),
            "results": source.get("Results_and_Benefits", ""),
            "implementation": source.get("Implementation_Requirements", ""),
            "maintenance": source.get("Maintenance", ""),
        }
        values.update(case["qty"])
        c = lambda key, r=row: f"{cols[key]}{r}"

        formulas = {
            "basin_m2": f'=IF({refs["depth"]}=0,0,{c("surface_m3")}/{refs["depth"]})',
            "grading_m2": f'={c("basin_m2")}*{refs["grade_mult"]}',
            "contingency_pct": (
                f'=IF({c("tier")}="Low",{refs["cont_low"]},'
                f'IF({c("tier")}="High",{refs["cont_high"]},{refs["cont_default"]}))'
            ),
            "general_hours": "="
            + "+".join(
                c(key) if rate is None else f"{c(key)}*{refs[rate]}" for key, rate in HOUR_TERMS
            ),
            "hours_per_ee": f'=IF({c("crew_n")}=0,0,{c("general_hours")}/{c("crew_n")})',
            "direct_labor": f'={c("general_hours")}*{refs["labor"]}',
            "specialty_tk": "="
            + "+".join(
                f"{c(key)}*{refs[rate + '_TK']}" for _k, _h, terms in SPEC_LINES for key, rate in terms
            ),
            "fee_dob": (
                f'=IF({c("dob_code")}=1,{refs["FEE_DOB1"]},'
                f'IF({c("dob_code")}=2,{refs["FEE_DOB2"]},'
                f'IF({c("dob_code")}=3,{refs["FEE_DOB3"]},0)))'
            ),
            "fee_parks": f'={c("parks_flag")}*{refs["FEE_PARKS"]}',
            "fee_dep": f'={c("dep_flag")}*{refs["FEE_DEP"]}',
            "fee_backflow": f'={c("backflow_n")}*{refs["FEE_BACKFLOW"]}',
            "permits": f'={c("fee_dob")}+{c("fee_parks")}+{c("fee_dep")}+{c("fee_backflow")}',
            "burden": f'={c("direct_labor")}*{refs["burden"]}',
            "liability": (
                f'=MAX({refs["liab_min"]},{refs["liab_pct"]}*'
                f'({c("equipment")}+{c("direct_labor")}+{c("specialty_h")}))'
            ),
            "freight": f'={c("equipment")}*{refs["freight"]}',
            "crew_days": (
                f'=IF(OR({c("crew_n")}=0,{refs["day_hours"]}=0),0,'
                f'{c("general_hours")}/({c("crew_n")}*{refs["day_hours"]}))'
            ),
            "mobilization": f'={refs["mob_base"]}+{refs["mob_day"]}*{c("crew_days")}',
            "haul": f'={c("ex_cy")}*{refs["haul"]}',
            "hybrid_direct": "=" + "+".join(c(key) for key in HYBRID_DIRECT_KEYS),
            "hybrid_contingency": f'={c("hybrid_direct")}*{c("contingency_pct")}',
            "hybrid_total": f'={c("hybrid_direct")}+{c("hybrid_contingency")}',
            "tk_labor": f'={c("general_hours")}*{refs["tk_rate"]}',
            "tk_direct": (
                f'={c("equipment")}*{refs["tk_factor"]}+{c("tk_labor")}+{c("specialty_tk")}'
                f'+{c("permits")}+{c("freight")}*{refs["tk_factor"]}+{c("haul")}'
            ),
            "tk_ohp": f'={c("tk_direct")}*{refs["ohp"]}',
            "tk_contingency": f'=({c("tk_direct")}+{c("tk_ohp")})*{c("contingency_pct")}',
            "turnkey_total": f'={c("tk_direct")}+{c("tk_ohp")}+{c("tk_contingency")}',
            "cheaper": (
                f'=IF({c("hybrid_total")}<={c("turnkey_total")},'
                f'"Hybrid ($"&TEXT({refs["labor"]},"0")&"/hr crew + specialty subs)",'
                f'"Full turnkey contractor")'
            ),
            "recommended": f'=MIN({c("hybrid_total")},{c("turnkey_total")})',
            "delta": f'=ABS({c("hybrid_total")}-{c("turnkey_total")})',
            "cost_m2": f'=IF({c("area_m2")}=0,"",{c("recommended")}/{c("area_m2")})',
            "cost_m2_hybrid": f'=IF({c("area_m2")}=0,"",{c("hybrid_total")}/{c("area_m2")})',
            "cost_m2_turnkey": f'=IF({c("area_m2")}=0,"",{c("turnkey_total")}/{c("area_m2")})',
            "maint_labor": f'={c("maint_hours")}*{refs["labor"]}',
            "maint_parts": (
                f'={c("filter_kits")}*{refs["PART_FILTER"]}'
                f'+{c("pump_services")}*{refs["PART_PUMP"]}'
                f'+{c("vacuum_events")}*{refs["PART_VACUUM"]}'
                f'+{c("replenish_cy")}*{refs["MAT_MULCH"]}'
            ),
            "maint_annual": f'={c("maint_labor")}+{c("maint_parts")}',
            "maint_5yr": (
                f'=IF({refs["esc"]}=0,{c("maint_annual")}*{refs["years"]},'
                f'{c("maint_annual")}*((1+{refs["esc"]})^{refs["years"]}-1)/{refs["esc"]})'
            ),
        }
        for key, _header, terms in EQUIP_LINES:
            formulas[key] = product_formula(terms, cols, row, refs)
        formulas["equipment"] = "=" + "+".join(c(key) for key, _header, _terms in EQUIP_LINES)
        for key, _header, terms in SPEC_LINES:
            formulas[key] = product_formula(terms, cols, row, refs)
        formulas["specialty_h"] = "=" + "+".join(c(key) for key, _header, _terms in SPEC_LINES)

        for key, _header, _width in headers:
            cell = ws.cell(row, list(cols).index(key) + 1)
            if key in formulas:
                cell.value = formulas[key]
                fmt = None
                fill = None
                if key in dollar_names or key in money_keys:
                    fmt = USD
                elif key in {"contingency_pct"}:
                    fmt = PCT
                elif key in {"cost_m2", "cost_m2_hybrid", "cost_m2_turnkey", "basin_m2", "grading_m2", "general_hours", "hours_per_ee", "crew_days"}:
                    fmt = NUM
                if key == "recommended":
                    fill = RECOMMENDED_FILL
                style_formula(cell, fmt, fill)
            else:
                cell.value = values[key]
                if key in input_keys:
                    fmt = NUM if key in {"area_m2", "gal", "soil_cy", "mulch_cy", "gutter_lf"} or key.endswith("_m2") or key.endswith("_m3") or key.endswith("_cy") or key.endswith("_lf") else INT
                    if key in {"paver_m2", "rg_m2", "bioswale_m2", "plant_m2", "porous_m2", "barrier_m2", "grid_m2", "precast_m3", "stone_m3", "surface_m3", "ex_cy", "prep_hours", "maint_hours", "replenish_cy", "soil_cy", "mulch_cy", "gal", "gutter_lf", "area_m2"}:
                        fmt = NUM
                    elif key == "tier":
                        fmt = None
                    else:
                        fmt = INT
                    style_input(cell, fmt)
                else:
                    style_formula(cell)
        if case["area_is_estimated"]:
            area_cell = ws.cell(row, list(cols).index("area_m2") + 1)
            area_cell.comment = Comment(
                "Planning area, not a figure from the benchmark text. Cost per m² and the Brownsville ratios use this cell.",
                "estimate_project_costs",
                width=240,
                height=70,
            )
        ws.row_dimensions[row].height = 48

    last_data = first_data + len(cases) - 1
    tier_col = cols["tier"]
    dob_col = cols["dob_code"]
    tier_dv = DataValidation(type="list", formula1='"Low,Default,High"', allow_blank=False)
    tier_dv.error = "Enter Low, Default, or High"
    tier_dv.add(f"{tier_col}{first_data}:{tier_col}{last_data}")
    dob_dv = DataValidation(type="list", formula1='"1,2,3"', allow_blank=False)
    dob_dv.add(f"{dob_col}{first_data}:{dob_col}{last_data}")
    flag_dv = DataValidation(type="list", formula1='"0,1"', allow_blank=False)
    flag_dv.add(f"{cols['parks_flag']}{first_data}:{cols['parks_flag']}{last_data}")
    flag_dv.add(f"{cols['dep_flag']}{first_data}:{cols['dep_flag']}{last_data}")
    ws.add_data_validation(tier_dv)
    ws.add_data_validation(dob_dv)
    ws.add_data_validation(flag_dv)

    cheaper_range = f"{cols['cheaper']}{first_data}:{cols['cheaper']}{last_data}"
    ws.conditional_formatting.add(
        cheaper_range,
        FormulaRule(formula=[f'LEFT({cols["cheaper"]}{first_data},6)="Hybrid"'], fill=RECOMMENDED_FILL),
    )
    ws.conditional_formatting.add(
        cheaper_range,
        FormulaRule(formula=[f'LEFT({cols["cheaper"]}{first_data},4)="Full"'], fill=PatternFill("solid", fgColor="FCE4D6")),
    )

    qty_start = cols["gal"]
    qty_end = cols["replenish_cy"]
    ws.column_dimensions.group(qty_start, qty_end, hidden=False)
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.page_setup.paperSize = ws.PAPERSIZE_TABLOID
    ws.print_title_rows = "1:5"
    ws.page_setup.horizontalCentered = True
    ws.oddFooter.left.text = "Reference projects are not additive"
    ws.oddFooter.right.text = "Page &P of &N"
    ws.sheet_view.zoomScale = 90
    ws.auto_filter.ref = f"A{header_row}:{get_column_letter(len(headers))}{last_data}"
    return cols, first_data, last_data


def xref(bench_cols: dict[str, str], key: str, row: int, case_letter: str) -> str:
    column = bench_cols[key]
    return (
        f"IFERROR(INDEX('{BENCH}'!{column}:{column},"
        f"MATCH(${case_letter}{row},'{BENCH}'!$A:$A,0)),0)"
    )


def write_sites(wb, sites, bench_cols, refs) -> tuple[dict[str, str], int, int, int]:
    ws = wb.create_sheet(SITES)
    ws.sheet_properties.tabColor = "C47B3A"
    ws.merge_cells("A1:H1")
    ws["A1"] = "Brownsville candidate sites — scaled from the planning benchmark"
    ws["A1"].font = TITLE_FONT
    ws.merge_cells("A2:P2")
    ws["A2"] = (
        "The planning case starts as Shortlist_Rank 1 from THE LIST. G2, G3, and G4 are overridden to CG02 because they are active gardens, not vacant lots. "
        "G1 stays on CG01 and shows CG02 beside it. Unadjusted capital scales by site m² ÷ benchmark m². "
        "Adjusted capital multiplies by the usable-footprint factor (Limited 25%, Moderate 50%, Full/Open 75%, Unknown uses the Unknown factor). "
        "The $1,200 mobilization base is multiplied by that estimate's area ratio, then crew-days are added, then the $600 minimum is applied. "
        "Permits, liability, and maintenance still use their own minimums. Yellow cells: area, available space, planning benchmark, and alternate case. "
        "The scope-comparison block is not in the portfolio total."
    )
    ws["A2"].font = NOTE_FONT
    ws["A2"].alignment = WRAP
    ws.row_dimensions[2].height = 48

    lead = [
        ("site_id", "Site ID", 12),
        ("name", "Site name", 36),
        ("typology", "Site typology", 18),
        ("address", "Address", 36),
        ("hub", "South Cloudburst Hub", 18),
        ("area", "Site area m²", 14),
        ("available_space", "Available space", 16),
        ("usable", "Usable footprint", 14),
        ("list_case", "Rank-1 case", 14),
        ("case_id", "Benchmark case", 16),
        ("match_status", "Match status", 22),
        ("benchmark", "Benchmark project", 28),
        ("intervention", "Intervention", 36),
        ("bench_area", "Benchmark area m²", 16),
        ("unadj_ratio", "Unadjusted area ratio", 16),
        ("adj_ratio", "Adjusted area ratio", 16),
    ]

    def block(tag: str, title_prefix: str):
        return [
            (f"{tag}_equip", f"{title_prefix} equipment $"),
            (f"{tag}_hours", f"{title_prefix} labor hours"),
            (f"{tag}_crew", f"{title_prefix} crew size"),
            (f"{tag}_hpe", f"{title_prefix} hours per employee"),
            (f"{tag}_labor", f"{title_prefix} direct labor $"),
            (f"{tag}_spec", f"{title_prefix} specialty contracts $"),
            (f"{tag}_dob", f"{title_prefix} DOB filing $"),
            (f"{tag}_parks", f"{title_prefix} Parks review $"),
            (f"{tag}_dep", f"{title_prefix} DEP review $"),
            (f"{tag}_bf", f"{title_prefix} backflow filing $"),
            (f"{tag}_permit_floor", f"{title_prefix} permit floor $"),
            (f"{tag}_permits", f"{title_prefix} permits $"),
            (f"{tag}_burden", f"{title_prefix} payroll burden $"),
            (f"{tag}_liability", f"{title_prefix} liability $"),
            (f"{tag}_freight", f"{title_prefix} freight $"),
            (f"{tag}_mob", f"{title_prefix} mobilization $"),
            (f"{tag}_haul", f"{title_prefix} debris haul $"),
            (f"{tag}_direct", f"{title_prefix} hybrid direct $"),
            (f"{tag}_cont", f"{title_prefix} hybrid contingency $"),
            (f"{tag}_hybrid", f"{title_prefix} hybrid total $"),
            (f"{tag}_tk_labor", f"{title_prefix} turnkey labor $"),
            (f"{tag}_tk_spec", f"{title_prefix} turnkey specialty $"),
            (f"{tag}_tk_direct", f"{title_prefix} turnkey direct $"),
            (f"{tag}_tk_ohp", f"{title_prefix} turnkey OH&P $"),
            (f"{tag}_tk_cont", f"{title_prefix} turnkey contingency $"),
            (f"{tag}_turnkey", f"{title_prefix} turnkey total $"),
            (f"{tag}_method", f"{title_prefix} cheaper delivery"),
            (f"{tag}_capital", f"{title_prefix} recommended capital $"),
            (f"{tag}_annual", f"{title_prefix} annual maintenance $"),
            (f"{tag}_maint5", f"{title_prefix} 5-year maintenance $"),
            (f"{tag}_tco", f"{title_prefix} 5-year total cost $"),
            (f"{tag}_unit", f"{title_prefix} $ / site m²"),
        ]

    adj_defs = block("adj", "Adjusted")
    unadj_defs = block("unadj", "Unadjusted")
    alt_defs = block("alt", "Alternate")
    compare_lead = [
        ("alt_case", "Alternate case", 16),
        ("scope_note", "Scope note", 56),
        ("alt_project", "Alternate project", 28),
        ("alt_bench_area", "Alternate benchmark m²", 18),
        ("alt_unadj_ratio", "Alternate unadjusted ratio", 18),
        ("alt_adj_ratio", "Alternate adjusted ratio", 18),
        ("alt_unscaled", "Alternate unscaled capital $", 20),
        ("cg02_package", "CG02 one-package capital $", 20),
        ("alt_vs_plan", "Planning minus alternate $", 20),
    ]
    def header_width(key, header):
        if "delivery" in header or "maintenance" in header or "capital" in header or "total" in header:
            return 18
        return 16
    all_headers = (
        lead
        + [(key, header, header_width(key, header)) for key, header in adj_defs]
        + [(key, header, header_width(key, header)) for key, header in unadj_defs]
        + compare_lead
        + [(key, header, header_width(key, header)) for key, header in alt_defs]
    )

    header_row = 5
    group_row = 4
    cols = {}
    for index, (key, header, width) in enumerate(all_headers, start=1):
        cols[key] = get_column_letter(index)
        cell = ws.cell(header_row, index, header)
        style_header(cell)
        if key.startswith("unadj_"):
            cell.fill = UNADJ_FILL
        elif key.startswith("alt_") or key in {"scope_note", "cg02_package"}:
            cell.fill = PatternFill("solid", fgColor="1D4E89")
        ws.column_dimensions[cols[key]].width = width
    ws.row_dimensions[header_row].height = 36

    def merge_group(start_key, end_key, title, fill):
        start = cols[start_key]
        end = cols[end_key]
        ws.merge_cells(f"{start}{group_row}:{end}{group_row}")
        cell = ws.cell(group_row, list(cols).index(start_key) + 1, title)
        cell.fill = fill
        cell.font = HEADER_FONT
        cell.alignment = CENTER

    merge_group("site_id", "adj_ratio", "Site, planning match, and scaling ratios", HEADER_FILL)
    merge_group("adj_equip", "adj_unit", "Available-space-adjusted estimate (planning case)", HEADER_FILL)
    merge_group("unadj_equip", "unadj_unit", "Unadjusted 1:1 area estimate", UNADJ_FILL)
    merge_group(
        "alt_case",
        "alt_unit",
        "Scope comparison — not included in the portfolio total",
        PatternFill("solid", fgColor="1D4E89"),
    )
    ws.row_dimensions[group_row].height = 22

    first = header_row + 1
    case_letter = cols["case_id"]
    cg02_lookup = (
        f"IFERROR(INDEX('{BENCH}'!{bench_cols['recommended']}:{bench_cols['recommended']},"
        f"MATCH(\"CG02\",'{BENCH}'!$A:$A,0)),\"\")"
    )
    for offset, site in enumerate(sites):
        row = first + offset
        c = lambda key, r=row: f"{cols[key]}{r}"

        def scaled(tag: str, ratio_key: str, match_letter: str, optional: bool = False) -> dict[str, str]:
            def x(key, r=row):
                return xref(bench_cols, key, r, match_letter)

            ratio = c(ratio_key)
            crew = c(f"{tag}_crew")
            hours = c(f"{tag}_hours")
            equip = c(f"{tag}_equip")
            labor = c(f"{tag}_labor")
            spec = c(f"{tag}_spec")
            permits = c(f"{tag}_permits")
            formulas = {
                f"{tag}_equip": f"={x('equipment')}*{ratio}",
                f"{tag}_hours": f"={x('general_hours')}*{ratio}",
                f"{tag}_crew": f"={x('crew_n')}",
                f"{tag}_hpe": f"=IF({crew}=0,0,{hours}/{crew})",
                f"{tag}_labor": f"={hours}*{refs['labor']}",
                f"{tag}_spec": f"={x('specialty_h')}*{ratio}",
                f"{tag}_dob": f"={x('fee_dob')}*{ratio}",
                f"{tag}_parks": f"={x('fee_parks')}*{ratio}",
                f"{tag}_dep": f"={x('fee_dep')}*{ratio}",
                f"{tag}_bf": f"={x('fee_backflow')}*{ratio}",
                f"{tag}_permit_floor": (
                    f"=MAX(0,{refs['min_permit']}-({c(f'{tag}_dob')}+{c(f'{tag}_parks')}+{c(f'{tag}_dep')}+{c(f'{tag}_bf')}))"
                ),
                f"{tag}_permits": f"={c(f'{tag}_dob')}+{c(f'{tag}_parks')}+{c(f'{tag}_dep')}+{c(f'{tag}_bf')}+{c(f'{tag}_permit_floor')}",
                f"{tag}_burden": f"={labor}*{refs['burden']}",
                f"{tag}_liability": (
                    f"=MAX({refs['liab_min']},{refs['liab_pct']}*({equip}+{labor}+{spec}))"
                ),
                f"{tag}_freight": f"={equip}*{refs['freight']}",
                f"{tag}_mob": (
                    f"=MAX({refs['min_mob']},{refs['mob_base']}*{ratio}+{refs['mob_day']}*"
                    f"IF(OR({crew}=0,{refs['day_hours']}=0),0,{hours}/({crew}*{refs['day_hours']})))"
                ),
                f"{tag}_haul": f"={x('haul')}*{ratio}",
                f"{tag}_direct": (
                    f"={equip}+{labor}+{spec}+{permits}+{c(f'{tag}_burden')}+{c(f'{tag}_liability')}"
                    f"+{c(f'{tag}_freight')}+{c(f'{tag}_mob')}+{c(f'{tag}_haul')}"
                ),
                f"{tag}_cont": f"={c(f'{tag}_direct')}*{x('contingency_pct')}",
                f"{tag}_hybrid": f"={c(f'{tag}_direct')}+{c(f'{tag}_cont')}",
                f"{tag}_tk_labor": f"={hours}*{refs['tk_rate']}",
                f"{tag}_tk_spec": f"={x('specialty_tk')}*{ratio}",
                f"{tag}_tk_direct": (
                    f"={equip}*{refs['tk_factor']}+{c(f'{tag}_tk_labor')}+{c(f'{tag}_tk_spec')}"
                    f"+{permits}+{c(f'{tag}_freight')}*{refs['tk_factor']}+{c(f'{tag}_haul')}"
                ),
                f"{tag}_tk_ohp": f"={c(f'{tag}_tk_direct')}*{refs['ohp']}",
                f"{tag}_tk_cont": f"=({c(f'{tag}_tk_direct')}+{c(f'{tag}_tk_ohp')})*{x('contingency_pct')}",
                f"{tag}_turnkey": f"={c(f'{tag}_tk_direct')}+{c(f'{tag}_tk_ohp')}+{c(f'{tag}_tk_cont')}",
                f"{tag}_method": (
                    f'=IF({c(f"{tag}_hybrid")}<={c(f"{tag}_turnkey")},'
                    f'"Hybrid ($"&TEXT({refs["labor"]},"0")&"/hr crew + specialty subs)",'
                    f'"Full turnkey contractor")'
                ),
                f"{tag}_capital": f"=MIN({c(f'{tag}_hybrid')},{c(f'{tag}_turnkey')})",
                f"{tag}_annual": f"=MAX({refs['min_maint']},{x('maint_annual')}*{ratio})",
                f"{tag}_maint5": (
                    f"=IF({refs['esc']}=0,{c(f'{tag}_annual')}*{refs['years']},"
                    f"{c(f'{tag}_annual')}*((1+{refs['esc']})^{refs['years']}-1)/{refs['esc']})"
                ),
                f"{tag}_tco": f"={c(f'{tag}_capital')}+{c(f'{tag}_maint5')}",
                f"{tag}_unit": f'=IF({c("area")}=0,"",{c(f"{tag}_capital")}/{c("area")})',
            }
            if not optional:
                return formulas
            wrapped = {}
            guard = f'OR({c("alt_case")}="",{c(ratio_key)}="")'
            for key, formula in formulas.items():
                body = formula[1:]
                wrapped[key] = f'=IF({guard},"",{body})'
            return wrapped

        identity = {
            "site_id": site["site_id"],
            "name": site["name"],
            "typology": site["typology"],
            "address": site["address"],
            "hub": site["hub"],
            "area": site["area"],
            "available_space": site["available_space"],
            "list_case": site["rank_case"],
            "case_id": site["case_id"],
            "alt_case": site["alt_case"],
            "scope_note": site["scope_note"],
        }
        formulas = {
            "usable": (
                f'=IF({c("available_space")}="Limited",{refs["limited"]},'
                f'IF({c("available_space")}="Moderate",{refs["moderate"]},'
                f'IF(OR({c("available_space")}="Full",{c("available_space")}="Open",{c("available_space")}="Full/Open"),'
                f'{refs["full"]},{refs["unknown"]})))'
            ),
            "match_status": (
                f'=IF({c("case_id")}={c("list_case")},"Rank 1 from THE LIST","Override of rank 1")'
            ),
            "benchmark": f"={xref(bench_cols, 'project', row, case_letter)}",
            "intervention": f"={xref(bench_cols, 'intervention', row, case_letter)}",
            "bench_area": f"={xref(bench_cols, 'area_m2', row, case_letter)}",
            "unadj_ratio": f'=IF({c("bench_area")}=0,"",{c("area")}/{c("bench_area")})',
            "adj_ratio": f'=IF({c("unadj_ratio")}="","",{c("unadj_ratio")}*{c("usable")})',
        }
        formulas.update(scaled("adj", "adj_ratio", case_letter))
        formulas.update(scaled("unadj", "unadj_ratio", case_letter))
        alt_letter = cols["alt_case"]
        formulas.update(
            {
                "alt_project": f'=IF({c("alt_case")}="","",{xref(bench_cols, "project", row, alt_letter)})',
                "alt_bench_area": f'=IF({c("alt_case")}="","",{xref(bench_cols, "area_m2", row, alt_letter)})',
                "alt_unadj_ratio": (
                    f'=IF(OR({c("alt_case")}="",{c("alt_bench_area")}="",{c("alt_bench_area")}=0),"",'
                    f'{c("area")}/{c("alt_bench_area")})'
                ),
                "alt_adj_ratio": f'=IF({c("alt_unadj_ratio")}="","",{c("alt_unadj_ratio")}*{c("usable")})',
                "alt_unscaled": f'=IF({c("alt_case")}="","",{xref(bench_cols, "recommended", row, alt_letter)})',
                "cg02_package": f"={cg02_lookup}" if site["site_id"] in GARDEN_SCOPE else '=""',
                "alt_vs_plan": f'=IF({c("alt_capital")}="","",{c("adj_capital")}-{c("alt_capital")})',
            }
        )
        formulas.update(scaled("alt", "alt_adj_ratio", alt_letter, optional=True))

        dollar_prefixes = (
            "equip",
            "labor",
            "spec",
            "dob",
            "parks",
            "dep",
            "bf",
            "permit",
            "burden",
            "liability",
            "freight",
            "mob",
            "haul",
            "direct",
            "cont",
            "hybrid",
            "tk_",
            "turnkey",
            "capital",
            "annual",
            "maint5",
            "tco",
        )
        for key, _header, _width in all_headers:
            cell = ws.cell(row, list(cols).index(key) + 1)
            if key in formulas:
                cell.value = formulas[key]
                fmt = USD
                fill = None
                if key in {"usable"}:
                    fmt = PCT
                elif key in {"unadj_ratio", "adj_ratio", "alt_unadj_ratio", "alt_adj_ratio"}:
                    fmt = RATIO
                elif key.endswith("_hours") or key.endswith("_hpe") or key.endswith("_unit") or key in {"bench_area", "alt_bench_area"}:
                    fmt = NUM
                elif key.endswith("_crew") or key in {"match_status", "benchmark", "intervention", "scope_note", "alt_project"}:
                    fmt = None
                elif key.endswith("_method"):
                    fmt = None
                if key == "adj_capital":
                    fill = RECOMMENDED_FILL
                style_formula(cell, fmt, fill)
            else:
                cell.value = identity[key]
                if key in {"area", "available_space", "case_id", "alt_case"}:
                    fmt = NUM if key == "area" else None
                    style_input(cell, fmt)
                else:
                    style_formula(cell)
        ws.row_dimensions[row].height = 48

    last = first + len(sites) - 1
    total = last + 1
    ws.cell(total, 1, "Portfolio total").font = TOTAL_FONT
    ws.cell(total, 1).fill = TOTAL_FILL
    for col in range(1, len(all_headers) + 1):
        cell = ws.cell(total, col)
        cell.fill = TOTAL_FILL
        cell.font = TOTAL_FONT
        cell.border = THIN
    sum_keys = [
        key
        for key, _header, _width in all_headers
        if not key.startswith("alt")
        and key
        not in {
            "site_id",
            "name",
            "typology",
            "address",
            "hub",
            "available_space",
            "usable",
            "list_case",
            "case_id",
            "match_status",
            "benchmark",
            "intervention",
            "bench_area",
            "unadj_ratio",
            "adj_ratio",
            "scope_note",
            "cg02_package",
            "adj_method",
            "unadj_method",
            "adj_crew",
            "unadj_crew",
            "adj_hpe",
            "unadj_hpe",
            "adj_unit",
            "unadj_unit",
        }
    ]
    for key in sum_keys:
        column = cols[key]
        cell = ws.cell(total, list(cols).index(key) + 1, f"=SUM({column}{first}:{column}{last})")
        cell.font = TOTAL_FONT
        cell.fill = TOTAL_FILL
        cell.number_format = NUM if key.endswith("_hours") else USD
        cell.border = THIN
        cell.alignment = LEFT
    for key, label_num in (("adj_unit", "adj_capital"), ("unadj_unit", "unadj_capital")):
        cell = ws.cell(
            total,
            list(cols).index(key) + 1,
            f'=IF({cols["area"]}{total}=0,"",{cols[label_num]}{total}/{cols["area"]}{total})',
        )
        cell.font = TOTAL_FONT
        cell.fill = TOTAL_FILL
        cell.number_format = NUM
        cell.border = THIN
    area_total = ws.cell(total, list(cols).index("area") + 1, f"=SUM({cols['area']}{first}:{cols['area']}{last})")
    area_total.font = TOTAL_FONT
    area_total.fill = TOTAL_FILL
    area_total.number_format = NUM
    ws.cell(total, 2, "Seven sites. Ratios are not summed.").font = TOTAL_FONT
    ws.cell(total, 2).fill = TOTAL_FILL

    space_dv = DataValidation(type="list", formula1='"Limited,Moderate,Full,Open,Full/Open,Unknown"', allow_blank=False)
    space_dv.add(f"{cols['available_space']}{first}:{cols['available_space']}{last}")
    ws.add_data_validation(space_dv)
    case_list = ",".join(case["id"] for case in CASES)
    alt_dv = DataValidation(type="list", formula1=f'"{case_list}"', allow_blank=True)
    alt_dv.add(f"{cols['alt_case']}{first}:{cols['alt_case']}{last}")
    ws.add_data_validation(alt_dv)
    ws.freeze_panes = "C6"
    ws.auto_filter.ref = f"A{header_row}:{get_column_letter(len(all_headers))}{last}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.page_setup.paperSize = ws.PAPERSIZE_TABLOID
    ws.print_title_rows = "1:5"
    ws.print_title_cols = "A:B"
    ws.oddFooter.left.text = "Adjusted column is the planning case"
    ws.oddFooter.right.text = "Page &P of &N"
    ws.sheet_view.zoomScale = 90
    ws.auto_filter.ref = f"A{header_row}:{get_column_letter(len(all_headers))}{last}"
    return cols, first, last, total


def write_executive(wb, site_cols, first, last, total):
    ws = wb.create_sheet(EXEC)
    ws.sheet_properties.tabColor = "1F4E46"
    ws.merge_cells("A1:H1")
    ws["A1"] = "Executive summary — seven Brownsville sites"
    ws["A1"].font = TITLE_FONT
    ws.merge_cells("A2:H2")
    ws["A2"] = (
        "Every number on this sheet is a formula pointed at Brownsville Site Estimates or Assumptions & Rates. "
        "Adjusted is the planning case: area ratio times the usable-footprint factor, with permit and mobilization floors. "
        "Unadjusted is the 1:1 area ratio only. Recommended capital is the cheaper of hybrid and full turnkey on each site."
    )
    ws["A2"].font = NOTE_FONT
    ws["A2"].alignment = WRAP
    ws.row_dimensions[2].height = 36

    def section(row, title, span=8):
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=span)
        cell = ws.cell(row, 1, title)
        cell.font = SECTION_FONT
        cell.fill = SECTION_FILL

    def metric(row, label, formula, fmt=USD):
        ws.cell(row, 1, label).font = BOLD
        ws.cell(row, 1).alignment = LEFT
        cell = ws.cell(row, 2, formula)
        style_formula(cell, fmt)
        return cell

    capital = site_cols["adj_capital"]
    unadj = site_cols["unadj_capital"]
    annual = site_cols["adj_annual"]
    maint5 = site_cols["adj_maint5"]
    tco = site_cols["adj_tco"]
    area = site_cols["area"]
    typology = site_cols["typology"]
    hub = site_cols["hub"]

    section(4, "Portfolio")
    metric(5, "Sites", f"=COUNTA('{SITES}'!{site_cols['site_id']}{first}:{site_cols['site_id']}{last})", INT)
    metric(6, "Site area m²", f"='{SITES}'!{area}{total}", NUM)
    metric(7, "Adjusted capital (recommended delivery)", f"='{SITES}'!{capital}{total}")
    metric(8, "Unadjusted capital (1:1 area ratio)", f"='{SITES}'!{unadj}{total}")
    metric(9, "Annual maintenance, adjusted", f"='{SITES}'!{annual}{total}")
    metric(10, "Five-year maintenance, adjusted", f"='{SITES}'!{maint5}{total}")
    metric(11, "Five-year total cost of ownership, adjusted", f"='{SITES}'!{tco}{total}")
    ws["A11"].fill = RECOMMENDED_FILL
    ws["B11"].fill = RECOMMENDED_FILL

    section(13, "By typology")
    type_headers = [
        "Typology",
        "Sites",
        "Area m²",
        "Adjusted capital",
        "Unadjusted capital",
        "Annual maintenance",
        "5-year maintenance",
        "5-year total cost",
        "Share of adjusted capital",
    ]
    for col, header in enumerate(type_headers, start=1):
        style_header(ws.cell(14, col, header))
    typologies = ["Community Garden", "Open Space", "Vacant Land"]
    for index, name in enumerate(typologies):
        row = 15 + index
        ws.cell(row, 1, name).font = BOLD
        ws.cell(row, 1).border = THIN
        criteria = f'"{name}"'
        data = f"'{SITES}'!{{col}}{first}:{{col}}{last}"
        ws.cell(row, 2, f"=COUNTIF('{SITES}'!{typology}{first}:{typology}{last},{criteria})")
        ws.cell(row, 3, f"=SUMIF('{SITES}'!{typology}{first}:{typology}{last},{criteria},'{SITES}'!{area}{first}:{area}{last})")
        ws.cell(row, 4, f"=SUMIF('{SITES}'!{typology}{first}:{typology}{last},{criteria},'{SITES}'!{capital}{first}:{capital}{last})")
        ws.cell(row, 5, f"=SUMIF('{SITES}'!{typology}{first}:{typology}{last},{criteria},'{SITES}'!{unadj}{first}:{unadj}{last})")
        ws.cell(row, 6, f"=SUMIF('{SITES}'!{typology}{first}:{typology}{last},{criteria},'{SITES}'!{annual}{first}:{annual}{last})")
        ws.cell(row, 7, f"=SUMIF('{SITES}'!{typology}{first}:{typology}{last},{criteria},'{SITES}'!{maint5}{first}:{maint5}{last})")
        ws.cell(row, 8, f"=SUMIF('{SITES}'!{typology}{first}:{typology}{last},{criteria},'{SITES}'!{tco}{first}:{tco}{last})")
        ws.cell(row, 9, f'=IF($B$7=0,"",D{row}/$B$7)')
        for col in range(2, 10):
            cell = ws.cell(row, col)
            style_formula(cell)
            if col == 2:
                cell.number_format = INT
            elif col == 3:
                cell.number_format = NUM
            elif col == 9:
                cell.number_format = PCT
            else:
                cell.number_format = USD
    ws.cell(18, 1, "Typology check (must be $0)").font = BOLD
    check = ws.cell(18, 4, "=D15+D16+D17-$B$7")
    style_formula(check, USD)
    ws.cell(18, 5, "=E15+E16+E17-$B$8")
    style_formula(ws.cell(18, 5), USD)

    section(20, "Inside and outside the South Cloudburst Hub")
    for col, header in enumerate(
        ["Hub relationship", "Sites", "Area m²", "Adjusted capital", "Unadjusted capital", "Annual maintenance", "5-year maintenance", "5-year total cost", "Share of adjusted capital"],
        start=1,
    ):
        style_header(ws.cell(21, col, header))
    hub_rows = [(22, "Inside South Cloudburst Hub", "Inside"), (23, "Outside South Cloudburst Hub", "Outside")]
    for row, label, status in hub_rows:
        ws.cell(row, 1, label).font = BOLD
        ws.cell(row, 1).border = THIN
        criteria = f'"{status}"'
        ws.cell(row, 2, f"=COUNTIF('{SITES}'!{hub}{first}:{hub}{last},{criteria})")
        ws.cell(row, 3, f"=SUMIF('{SITES}'!{hub}{first}:{hub}{last},{criteria},'{SITES}'!{area}{first}:{area}{last})")
        ws.cell(row, 4, f"=SUMIF('{SITES}'!{hub}{first}:{hub}{last},{criteria},'{SITES}'!{capital}{first}:{capital}{last})")
        ws.cell(row, 5, f"=SUMIF('{SITES}'!{hub}{first}:{hub}{last},{criteria},'{SITES}'!{unadj}{first}:{unadj}{last})")
        ws.cell(row, 6, f"=SUMIF('{SITES}'!{hub}{first}:{hub}{last},{criteria},'{SITES}'!{annual}{first}:{annual}{last})")
        ws.cell(row, 7, f"=SUMIF('{SITES}'!{hub}{first}:{hub}{last},{criteria},'{SITES}'!{maint5}{first}:{maint5}{last})")
        ws.cell(row, 8, f"=SUMIF('{SITES}'!{hub}{first}:{hub}{last},{criteria},'{SITES}'!{tco}{first}:{tco}{last})")
        ws.cell(row, 9, f'=IF($B$7=0,"",D{row}/$B$7)')
        for col in range(2, 10):
            cell = ws.cell(row, col)
            style_formula(cell)
            cell.number_format = INT if col == 2 else NUM if col == 3 else PCT if col == 9 else USD
    ws.cell(24, 1, "Hub check (must be $0)").font = BOLD
    style_formula(ws.cell(24, 4, "=D22+D23-$B$7"), USD)

    section(26, "Site detail (linked)")
    detail_headers = [
        "Site ID",
        "Site name",
        "Typology",
        "Hub",
        "Area m²",
        "Available space",
        "Benchmark",
        "Unadjusted ratio",
        "Adjusted ratio",
        "Adjusted capital",
        "Unadjusted capital",
        "Delivery method",
        "Annual maintenance",
        "5-year total cost",
    ]
    detail_keys = [
        "site_id",
        "name",
        "typology",
        "hub",
        "area",
        "available_space",
        "case_id",
        "unadj_ratio",
        "adj_ratio",
        "adj_capital",
        "unadj_capital",
        "adj_method",
        "adj_annual",
        "adj_tco",
    ]
    for col, header in enumerate(detail_headers, start=1):
        style_header(ws.cell(27, col, header))
    for offset in range(last - first + 1):
        src = first + offset
        dest = 28 + offset
        for col, key in enumerate(detail_keys, start=1):
            cell = ws.cell(dest, col, f"='{SITES}'!{site_cols[key]}{src}")
            fmt = None
            if key in {"adj_capital", "unadj_capital", "adj_annual", "adj_tco"}:
                fmt = USD
            elif key == "area":
                fmt = NUM
            elif key in {"unadj_ratio", "adj_ratio"}:
                fmt = RATIO
            style_formula(cell, fmt)
        if offset % 2 == 0:
            pass
    ws.cell(35, 1, "Portfolio total").font = TOTAL_FONT
    ws.cell(35, 1).fill = TOTAL_FILL
    for col, key in enumerate(detail_keys, start=1):
        cell = ws.cell(35, col)
        cell.fill = TOTAL_FILL
        cell.font = TOTAL_FONT
        cell.border = THIN
        if key in {"area", "adj_capital", "unadj_capital", "adj_annual", "adj_tco"}:
            cell.value = f"=SUM({get_column_letter(col)}28:{get_column_letter(col)}34)"
            cell.number_format = NUM if key == "area" else USD
            cell.font = TOTAL_FONT
            cell.fill = TOTAL_FILL

    ws.merge_cells("A37:H37")
    ws["A37"] = (
        "Vacant Land is the inventory typology for the two vacant lots (R1 Riverdale Avenue and R2 Thatford Avenue). "
        "Hub status is Cloudburst_Status from SITE INVENTORY: Inside or Outside the South Cloudburst Hub. "
        "Portfolio totals use the planning benchmark only. The garden scope comparison is not included above."
    )
    ws["A37"].font = NOTE_FONT
    ws["A37"].alignment = WRAP
    ws.row_dimensions[37].height = 32

    section(39, "Garden scope check")
    scope_headers = [
        "Site",
        "Rank-1 case",
        "Planning case",
        "Alternate case",
        "Planning adjusted capital",
        "Alternate adjusted capital",
        "Planning minus alternate",
        "Scope note",
    ]
    for col, header in enumerate(scope_headers, start=1):
        style_header(ws.cell(40, col, header))
        if col >= 4:
            ws.cell(40, col).fill = PatternFill("solid", fgColor="1D4E89")
    scope_keys = ["site_id", "list_case", "case_id", "alt_case", "adj_capital", "alt_capital", "alt_vs_plan", "scope_note"]
    for offset in range(last - first + 1):
        src = first + offset
        dest = 41 + offset
        for col, key in enumerate(scope_keys, start=1):
            cell = ws.cell(dest, col, f"='{SITES}'!{site_cols[key]}{src}")
            fmt = None
            if key in {"adj_capital", "alt_capital", "alt_vs_plan"}:
                fmt = USD
            style_formula(cell, fmt)
        ws.row_dimensions[dest].height = 48
    ws.merge_cells("A49:H49")
    ws["A49"] = (
        "G2, G3, and G4 are overridden from VL02 to CG02. VL02 is a temporary park on vacant land; those three sites are active gardens, "
        "and the benchmark text points CG02 at G2 and G4 in particular (G3 still needs a confirmed catchment). "
        "G1 stays on CG01, with CG02 shown beside it, because G1 is already a garden and CG01 is a full build. "
        "CG02's area is a 100 m² works footprint, so a scaled CG02 total is garden-wide retrofit intensity. "
        "The CG02 one-package column on Brownsville Site Estimates is that benchmark before area scaling. "
        "Change the yellow Benchmark case or Alternate case and this table follows. P1, R1, and R2 stay on rank 1."
    )
    ws["A49"].font = NOTE_FONT
    ws["A49"].alignment = WRAP
    ws.row_dimensions[49].height = 62

    widths = [36, 42, 18, 18, 28, 28, 26, 64, 24, 22, 24, 42, 22, 22]
    for index, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(index)].width = width
    ws.freeze_panes = "A4"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.page_setup.paperSize = ws.PAPERSIZE_TABLOID
    ws.page_setup.horizontalCentered = True
    ws.print_title_rows = "1:2"
    ws.oddFooter.left.text = "Planning estimate · not a bid"
    ws.oddFooter.right.text = "Page &P of &N"
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 110
    ws.sheet_view.view = "pageBreakPreview"
    ws.sheet_view.view = "normal"
    return ws


def default_rates() -> dict:
    """Mirror of the values written to Assumptions. The terminal summary uses these."""
    rates = {
        "labor": 30,
        "tk_rate": 95,
        "ohp": 0.16,
        "tk_factor": 1,
        "burden": 0.32,
        "liab_pct": 0.025,
        "liab_min": 450,
        "freight": 0.08,
        "mob_base": 1200,
        "mob_day": 280,
        "day_hours": 8,
        "haul": 95,
        "cont_low": 0.10,
        "cont_default": 0.12,
        "cont_high": 0.15,
        "min_permit": 450,
        "min_mob": 600,
        "min_maint": 300,
        "esc": 0.03,
        "years": 5,
        "depth": 0.40,
        "grade_mult": 1.50,
        "limited": 0.25,
        "moderate": 0.50,
        "full": 0.75,
        "unknown": 0.50,
        "MAT_GAL": 2.40,
        "MAT_TANKKIT": 240,
        "MAT_FLUSH": 95,
        "MAT_GUTTER": 22,
        "MAT_SHADE": 4800,
        "MAT_BED": 240,
        "MAT_SOIL": 95,
        "MAT_MULCH": 62,
        "MAT_SIP": 720,
        "MAT_PAVER": 155,
        "MAT_POROUS": 85,
        "MAT_GRID": 55,
        "MAT_RG": 110,
        "MAT_BIOSWALE": 140,
        "MAT_PLANT": 55,
        "MAT_PIPE": 32,
        "MAT_BARRIER": 135,
        "MAT_TREE": 680,
        "MAT_TRENCH": 3200,
        "MAT_PRECAST": 1100,
        "MAT_STONE": 75,
        "MAT_PUMP": 2800,
        "MAT_SENSOR": 1150,
        "MAT_FURN": 2400,
        "MAT_SEAT": 950,
        "MAT_PLANTER": 1800,
        "MAT_BACKFLOW": 750,
        "MAT_BASIN": 240,
        "SUB_PLUMB": 1800,
        "SUB_PLUMB_TK": 1700,
        "SUB_PAVE": 185,
        "SUB_PAVE_TK": 145,
        "SUB_POROUS": 140,
        "SUB_POROUS_TK": 105,
        "SUB_ELEC": 2200,
        "SUB_ELEC_TK": 1900,
        "SUB_SENSOR": 600,
        "SUB_SENSOR_TK": 500,
        "SUB_PRECAST": 900,
        "SUB_PRECAST_TK": 740,
        "SUB_STONE": 150,
        "SUB_STONE_TK": 115,
        "SUB_TRENCH": 4500,
        "SUB_TRENCH_TK": 3600,
        "SUB_GRADE": 70,
        "SUB_GRADE_TK": 55,
        "SUB_BASIN": 160,
        "SUB_BASIN_TK": 125,
        "SUB_BIOSWALE": 240,
        "SUB_BIOSWALE_TK": 190,
        "HR_BED": 3.5,
        "HR_SYSTEM": 14,
        "HR_GUTTER": 0.18,
        "HR_SHADE": 28,
        "HR_SIP": 10,
        "HR_PLANT": 0.40,
        "HR_FURN": 8,
        "HR_TREE": 3.5,
        "HR_SEAT": 3,
        "HR_PLANTER": 6,
        "HR_GRID": 0.45,
        "HR_PAVE_FINISH": 0.08,
        "HR_POROUS_FINISH": 0.05,
        "HR_SENSOR": 2,
        "PART_FILTER": 65,
        "PART_PUMP": 450,
        "PART_VACUUM": 950,
        "FEE_DOB1": 350,
        "FEE_DOB2": 1200,
        "FEE_DOB3": 2800,
        "FEE_PARKS": 500,
        "FEE_DEP": 750,
        "FEE_BACKFLOW": 420,
    }
    return rates


def print_summary(cases, sites, rates):
    print()
    print("Benchmark cases — recommended capital is the lower of hybrid and full turnkey")
    print(f"{'Case':<6}{'Project':<42}{'Area':>8}{'Hybrid':>14}{'Turnkey':>14}  {'Use':<8}{'$/m2':>8}{'Maint/yr':>12}  Area")
    evaluated = {}
    for case in cases:
        result = evaluate_case(case["qty"], case["tier"], rates)
        result["crew_n"] = case["qty"]["crew_n"]
        evaluated[case["id"]] = result
        use = "Hybrid" if result["cheaper_is_hybrid"] else "Turnkey"
        source = "estimated" if case["area_is_estimated"] else "recorded"
        per_m2 = result["recommended"] / case["area"] if case["area"] else 0
        name = case["source"].get("Project_Name", "")[:40]
        print(
            f"{case['id']:<6}{name:<42}{case['area']:>8.0f}{money(result['hybrid_total']):>14}"
            f"{money(result['turnkey_total']):>14}  {use:<8}{per_m2:>8.0f}{money(result['maint_annual']):>12}  {source}"
        )

    print()
    print("Brownsville sites — planning case (G2–G4 overridden to CG02)")
    print(
        f"{'Site':<6}{'Name':<28}{'Space':<10}{'Case':<6}{'Unadj x':>8}{'Adj x':>8}"
        f"{'Unadj $':>14}{'Adjusted $':>14}  {'Delivery':<8}{'Maint/yr':>12}{'5-yr TCO':>14}"
    )
    portfolio_adj = 0.0
    portfolio_unadj = 0.0
    portfolio_annual = 0.0
    portfolio_tco = 0.0
    by_type = {}
    by_hub = {}
    for site in sites:
        bench = evaluated[site["case_id"]]
        ratio = site["area"] / next(case["area"] for case in cases if case["id"] == site["case_id"])
        factor = usable_factor(site["available_space"], rates)
        unadj = scale_case(bench, ratio, rates)
        adj = scale_case(bench, ratio * factor, rates)
        delivery = "Hybrid" if adj["cheaper_is_hybrid"] else "Turnkey"
        portfolio_adj += adj["recommended"]
        portfolio_unadj += unadj["recommended"]
        portfolio_annual += adj["annual"]
        portfolio_tco += adj["tco"]
        by_type.setdefault(site["typology"], {"n": 0, "adj": 0.0, "unadj": 0.0})
        by_type[site["typology"]]["n"] += 1
        by_type[site["typology"]]["adj"] += adj["recommended"]
        by_type[site["typology"]]["unadj"] += unadj["recommended"]
        by_hub.setdefault(site["hub"], {"n": 0, "adj": 0.0})
        by_hub[site["hub"]]["n"] += 1
        by_hub[site["hub"]]["adj"] += adj["recommended"]
        print(
            f"{site['site_id']:<6}{site['name'][:26]:<28}{site['available_space']:<10}{site['case_id']:<6}"
            f"{ratio:>8.3f}{ratio * factor:>8.3f}{money(unadj['recommended']):>14}{money(adj['recommended']):>14}"
            f"  {delivery:<8}{money(adj['annual']):>12}{money(adj['tco']):>14}"
        )
    print()
    print(f"Portfolio adjusted capital     {money(portfolio_adj)}")
    print(f"Portfolio unadjusted capital   {money(portfolio_unadj)}")
    print(f"Portfolio annual maintenance   {money(portfolio_annual)}")
    print(f"Portfolio 5-year TCO           {money(portfolio_tco)}")
    for name, bucket in by_type.items():
        print(f"  {name:<20} {bucket['n']} sites   adjusted {money(bucket['adj']):>12}   unadjusted {money(bucket['unadj']):>12}")
    for name, bucket in by_hub.items():
        label = "Inside hub" if name == "Inside" else "Outside hub"
        print(f"  {label:<20} {bucket['n']} sites   adjusted {money(bucket['adj']):>12}")
    print()
    print("Garden scope check")
    areas = {case["id"]: case["area"] for case in cases}
    for site in sites:
        if not site["alt_case"]:
            continue
        alt_bench = evaluated[site["alt_case"]]
        alt_ratio = site["area"] / areas[site["alt_case"]]
        factor = usable_factor(site["available_space"], rates)
        alt_adj = scale_case(alt_bench, alt_ratio * factor, rates)
        plan_bench = evaluated[site["case_id"]]
        plan_ratio = site["area"] / areas[site["case_id"]]
        plan_adj = scale_case(plan_bench, plan_ratio * factor, rates)
        print(
            f"  {site['site_id']} rank {site['rank_case']}  planning {site['case_id']} {money(plan_adj['recommended'])}"
            f"   alternate {site['alt_case']} {money(alt_adj['recommended'])}"
            f"   CG02 package {money(evaluated['CG02']['recommended'])}"
        )
    print("  G2–G4 planning cases are CG02. G1 stays CG01, with CG02 as the comparison.")
    print("  CG02 area is a 100 m² works footprint, so scaled CG02 is garden-wide intensity, not one tank package.")
    return evaluated


def main() -> None:
    if SOURCE.resolve() == OUTPUT.resolve():
        raise SystemExit("Refusing to overwrite Master Framework.xlsx")
    source_stat = SOURCE.stat()
    benchmarks, inventory, shortlist = load_framework()
    cases = prepare_cases(benchmarks)
    sites = rank_one_matches(inventory, shortlist, {case["id"] for case in cases})
    apply_garden_scope(sites, {case["id"] for case in cases})
    rates = default_rates()

    wb = Workbook()
    refs = write_assumptions(wb)
    bench_cols, _bench_first, _bench_last = write_benchmark(wb, cases, refs)
    site_cols, first, last, total = write_sites(wb, sites, bench_cols, refs)
    summary = write_executive(wb, site_cols, first, last, total)
    wb.active = summary
    wb.calculation.calcMode = "auto"
    wb.calculation.fullCalcOnLoad = True
    wb.properties.title = "Brownsville Stormwater Cost Estimates"
    wb.properties.creator = "scripts/estimate_project_costs.py"
    wb.properties.subject = "Formula-driven 2026 NYC planning estimates"
    wb.properties.description = (
        "Built from Master Framework.xlsx. Yellow cells are inputs. Totals are Excel formulas."
    )
    wb.save(OUTPUT)

    after = SOURCE.stat()
    if (after.st_size, after.st_mtime_ns) != (source_stat.st_size, source_stat.st_mtime_ns):
        raise SystemExit("Master Framework.xlsx changed during the run. That should not happen.")

    print(f"Wrote {OUTPUT.relative_to(ROOT)}")
    print(f"Read-only source {SOURCE.name} was not modified ({source_stat.st_size:,} bytes).")
    print("Open the workbook in Excel. fullCalcOnLoad is set, so totals calculate on open.")
    print_summary(cases, sites, rates)


if __name__ == "__main__":
    main()
