"""Write the thesis Chapter 4 structural systems as DLCA BuildingInventory JSON.

Source: the thesis inventory workbook (case_study_kgco2e_NRMCA.xlsx), read the
same way the thesis code reads it (mat_func.py and the *_system.py scripts).
Writes six files: {timber, steel, concrete}_{carb, nocarb}.json, validated by
dlca's own schema before writing.

    uv run --with openpyxl python review/fk/validation/make_inventories.py \
        ~/DLCA-Transparency-main/DLCA_package/case_study/case_study_kgco2e_NRMCA.xlsx \
        review/fk/validation/data/inventories

Mapping choices are listed in MAPPING below and repeated in the workbook.
"""

import json
import sys
from pathlib import Path

import pandas as pd

from dlca.inventory import BuildingInventory

xlsx, outdir = Path(sys.argv[1]), Path(sys.argv[2])
outdir.mkdir(parents=True, exist_ok=True)

RSP = 60
DENSITY = 2400.0  # kg/m3, the thesis wall idealisation (mat_func.wall_idealization)
WALL_THICKNESS = 0.6  # m; LENGTH_ONLY faces: two faces of L x H per L x W x H
FACE_AREA_PER_M3 = 1 / WALL_THICKNESS  # each face; two faces = 2 / 0.6 m2 per m3
EOL_RADIUS_MM = 50.0  # 10 cm diameter spheres (thesis Table 3-3; code radius 0.05 m)
EOL_YEARS = 1  # Chapter 4: first year of end-of-life carbonation only

MAPPING = [
    (
        "Study period",
        "Service life 60 yr",
        "study_period = 60. DLCA places C1-C4 in year 61 (record 0014); the thesis in year 60.",
    ),
    ("Steel, CMU, mortar", "kg and kgCO2 (EPD GWI as CO2)", "unit 'kg'; A1-A3 co2 = kgCO2 / kg"),
    ("Concrete mixes", "kg and kgCO2", f"unit 'm3', quantity = kg / {DENSITY:g}; A1-A3 co2 per m3"),
    (
        "Glulam, plywood",
        "kgBio (kg CO2/kg), Rotation Period 40, Cherubini Gaussian, no biogenic release entered",
        "biogenic {co2: kgBio, regrowth: 'gaussian', rotation: 40, released_co2: 0}",
    ),
    (
        "Other emissions",
        "A4 in year 0 and EOL (C2-C4, Tally) at end of life, whole system",
        "pseudo-material 'A4 and end of life (Tally)', 1 item; A4 co2 = A4; C4 co2 = EOL "
        "(C2-C4 lumped; C1-C4 are timed alike, so the module only changes the label)",
    ),
    (
        "Wall idealisation",
        "0.6 m thick wall, 3 m high, length from mass; faces LENGTH_ONLY",
        f"surfaces: two faces, area {FACE_AREA_PER_M3:.6f} m2 per m3 each (= 1 / 0.6)",
    ),
    (
        "Strength",
        "Comp. Strength (MPa): 34.5 (5000 psi), 41.4 (6000 psi)",
        "strength_class '25-35' and '>35'",
    ),
    ("Cement", "NRMCA 'Cement' kg/m3 (Portland part; fly ash separate)", "carbonation.cement"),
    (
        "Superstructure exposure",
        "XC I, 800 ppm, uncoated and unclad",
        "exposure 'indoors', cover 'none'",
    ),
    (
        "Foundation exposure (system_sub_conc)",
        "XC II, 260 ppm (ground)",
        "exposure 'buried' (judgement; 'wet' is the alternative)",
    ),
    (
        "End of life",
        "Scenario S1 (code numbering): crushed to 10 cm spheres, first year only",
        f"end_of_life {{radius: {EOL_RADIUS_MM:g} mm, years: {EOL_YEARS}}}",
    ),
    (
        "Share carbonated",
        "phi_c = 1 (all cement paste)",
        "degree_of_carbonation left at DLCA default 0.75 (DLCA's model as published)",
    ),
    (
        "CO2 concentration, SCM/CSH credit",
        "Used by the thesis model",
        "No DLCA equivalent (built into Lagerblad's k; no SCM credit)",
    ),
    ("CMU, mortar carbonation", "Not carbonated in the thesis", "No carbonation field"),
]

nrmca = pd.read_excel(xlsx, sheet_name="NRMCA")


def strength_class(mpa: float) -> str:
    if mpa < 15:
        return "<15"
    if mpa < 25:
        return "15-25"
    if mpa <= 35:
        return "25-35"
    return ">35"


# (label, kind, sheet row, NRMCA mix row, foundation?) exactly as the thesis scripts.
# kind: "mat" (system_mat), "bio" (system_bio), "conc" (system_conc / system_sub_conc)
SYSTEMS = {
    "timber": (
        "timber_ei",
        [
            ("Glulam", "bio", 0, None, False),
            ("Steel", "mat", 1, None, False),
            ("Plywood", "bio", 2, None, False),
            ("5000-00", "conc", 3, 0, False),
            ("6000-00", "conc", 4, 1, False),
            ("5000-30-FA", "conc", 5, 2, True),
            ("6000-30-FA", "conc", 6, 3, False),
            ("CMU", "mat", 7, None, False),
            ("Mortar", "mat", 8, None, False),
        ],
    ),
    "steel": (
        "steel_ei",
        [
            ("Steel", "mat", 1, None, False),
            ("Plywood", "bio", 2, None, False),
            ("5000-00", "conc", 3, 0, False),
            ("6000-00", "conc", 4, 1, False),
            ("5000-30-FA", "conc", 5, 2, True),
            ("6000-30-FA_sub", "conc", 6, 3, True),
            ("6000-30-FA", "conc", 7, 3, False),
            ("CMU", "mat", 8, None, False),
            ("Mortar", "mat", 9, None, False),
        ],
    ),
    "concrete": (
        "concrete_ei",
        [
            ("Steel", "mat", 1, None, False),
            ("Plywood", "bio", 2, None, False),
            ("5000-00", "conc", 3, 0, False),
            ("6000-00", "conc", 4, 1, False),
            ("5000-30-FA", "conc", 5, 2, True),
            ("6000-30-FA", "conc", 6, 3, False),
            ("CMU", "mat", 7, None, False),
            ("Mortar", "mat", 8, None, False),
        ],
    ),
}
ASSEMBLY = {
    "Glulam": "Wood",
    "Plywood": "Wood",
    "Steel": "Steel",
    "CMU": "Concrete",
    "Mortar": "Concrete",
}
TITLE = {"timber": "Mass timber", "steel": "Composite steel", "concrete": "Post-tensioned concrete"}


def concrete_name(label, foundation):
    base = {
        "5000-00": "Concrete 5000 psi, 0% SCM",
        "6000-00": "Concrete 6000 psi, 0% SCM",
        "5000-30-FA": "Concrete 5000 psi, 30% fly ash",
        "6000-30-FA": "Concrete 6000 psi, 30% fly ash",
        "6000-30-FA_sub": "Concrete 6000 psi, 30% fly ash",
    }[label]
    return base + (" (foundation)" if foundation else "")


written = []
for system, (sheet, rows) in SYSTEMS.items():
    inv = pd.read_excel(xlsx, sheet_name=sheet)
    for carb in (True, False):
        assemblies: dict[str, list] = {}
        for label, kind, i, mix, foundation in rows:
            kg, kgco2 = float(inv["kg"][i]), float(inv["kgCO2"][i])
            assert float(inv["kgCH4"][i]) == 0 and float(inv["kgN2O"][i]) == 0
            if kind == "conc":
                m3 = kg / DENSITY
                mat = {
                    "name": concrete_name(label, foundation),
                    "quantity": m3,
                    "unit": "m3",
                    "modules": {"A1-A3": {"co2": kgco2 / m3}},
                }
                if carb:
                    mpa = float(nrmca["Comp. Strength psi"][mix])
                    exposure = "buried" if foundation else "indoors"
                    mat["carbonation"] = {
                        "strength_class": strength_class(mpa),
                        "cement": float(nrmca["Cement"][mix]),
                        "surfaces": [
                            {"area": FACE_AREA_PER_M3, "exposure": exposure, "cover": "none"}
                        ]
                        * 2,
                        "end_of_life": {"radius": EOL_RADIUS_MM, "years": EOL_YEARS},
                    }
                assemblies.setdefault("Concrete", []).append(mat)
            else:
                mat = {
                    "name": label,
                    "quantity": kg,
                    "unit": "kg",
                    "modules": {"A1-A3": {"co2": kgco2 / kg}},
                }
                if kind == "bio":
                    mat["biogenic"] = {
                        "co2": float(inv["kgBio"][i]),
                        "regrowth": "gaussian",
                        "rotation": int(inv["Rotation Period"][i]),
                        "released_co2": 0.0,
                    }
                assemblies.setdefault(ASSEMBLY[label], []).append(mat)
        assemblies["Whole building"] = [
            {
                "name": "A4 and end of life (Tally)",
                "quantity": 1,
                "unit": "item",
                "modules": {
                    "A4": {"co2": float(inv["A4"][9])},
                    "C4": {"co2": float(inv["EOL"][9])},
                },
            }
        ]
        doc = {
            "schema": "dlca.building_inventory",
            "schema_version": 3,
            "name": f"Khajah (2023) Ch 4: {TITLE[system]} system, "
            f"{'with' if carb else 'without'} carbonation",
            "study_period": RSP,
            "assemblies": [{"name": n, "materials": m} for n, m in assemblies.items()],
        }
        BuildingInventory.model_validate(doc)  # DLCA's own validation
        path = outdir / f"{system}_{'carb' if carb else 'nocarb'}.json"
        path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        written.append(path)

(outdir / "mapping.json").write_text(json.dumps(MAPPING, indent=2) + "\n", encoding="utf-8")
for p in written:
    print("wrote", p)
