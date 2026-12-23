"""Convert the thesis Chapter 4 structural systems into DLCA input JSON.

Reads the thesis inventory workbook case_study_kgco2e_NRMCA.xlsx (Khajah 2023,
Chapter 4; DLCA-Transparency repository, DLCA_package/case_study/) the way the
thesis code reads it (mat_func.py and timber_system.py, steel_system.py,
concrete_system.py), and writes one `BuildingInventory` (schema version 3)
per structural system to tests/data/ch4/: timber.json, steel.json,
concrete.json. See tests/data/ch4/README.md.

Each file is the thesis "with carbonation" run: Gaussian regrowth (40 years)
for the wood and carbonation for every concrete mix. The thesis variants
(no carbonation, -1/+1, 75-year rotation, no replanting) differ from these
files in one or two fields, and the notebook makes them from the files.

Each file is validated with `BuildingInventory` before it is written.

    uv run --with openpyxl python review/fk/ch4/xlsx_to_inventory.py \
        PATH/TO/case_study_kgco2e_NRMCA.xlsx tests/data/ch4
"""

import json
import sys
from pathlib import Path

import pandas as pd

from dlca.inventory import BuildingInventory

xlsx, outdir = Path(sys.argv[1]).expanduser(), Path(sys.argv[2])
outdir.mkdir(parents=True, exist_ok=True)

DENSITY = 2400.0  # kg/m3, the thesis wall idealisation (mat_func.wall_idealization)
WALL = 0.6  # m; two faces of L x H per L x 0.6 x H, so 1/0.6 m2 per m3 each

nrmca = pd.read_excel(xlsx, sheet_name="NRMCA")


def strength_class(mpa: float) -> str:
    return "<15" if mpa < 15 else "15-25" if mpa < 25 else "25-35" if mpa <= 35 else ">35"


# (material, kind, sheet row, NRMCA row, foundation?) as in the thesis scripts.
# kind "mat": system_mat; "bio": system_bio; "conc": system_conc / system_sub_conc.
SYSTEMS = {
    "timber": (
        "timber_ei",
        "Mass timber",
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
        "Composite steel",
        [
            ("Steel", "mat", 1, None, False),
            ("Plywood", "bio", 2, None, False),
            ("5000-00", "conc", 3, 0, False),
            ("6000-00", "conc", 4, 1, False),
            ("5000-30-FA", "conc", 5, 2, True),
            ("6000-30-FA", "conc", 6, 3, True),
            ("6000-30-FA", "conc", 7, 3, False),
            ("CMU", "mat", 8, None, False),
            ("Mortar", "mat", 9, None, False),
        ],
    ),
    "concrete": (
        "concrete_ei",
        "Post-tensioned concrete",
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
MIX = {
    "5000-00": "Concrete 5000 psi, 0% SCM",
    "6000-00": "Concrete 6000 psi, 0% SCM",
    "5000-30-FA": "Concrete 5000 psi, 30% fly ash",
    "6000-30-FA": "Concrete 6000 psi, 30% fly ash",
}

for system, (sheet, title, rows) in SYSTEMS.items():
    inv = pd.read_excel(xlsx, sheet_name=sheet)
    assemblies: dict[str, list] = {}
    for label, kind, i, mix, foundation in rows:
        kg, kgco2 = float(inv["kg"][i]), float(inv["kgCO2"][i])
        assert float(inv["kgCH4"][i]) == 0 and float(inv["kgN2O"][i]) == 0  # CO2 only
        if kind == "conc":
            m3 = kg / DENSITY
            mat = {
                "name": MIX[label] + (" (foundation)" if foundation else ""),
                "quantity": m3,
                "unit": "m3",
                "modules": {"A1-A3": {"co2": kgco2 / m3}},
                "carbonation": {
                    "strength_class": strength_class(float(nrmca["Comp. Strength psi"][mix])),
                    "cement": float(nrmca["Cement"][mix]),  # Portland part, kg/m3
                    "surfaces": [
                        {
                            "area": 2 / WALL,
                            "exposure": "buried" if foundation else "indoors",
                            "cover": "none",
                        }
                    ],
                    "end_of_life": {"radius": 50.0, "years": 1},
                },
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
                }
            assemblies.setdefault(ASSEMBLY[label], []).append(mat)
    # The thesis "other emissions": A4 (year 0) and Tally end of life (C2-C4) of
    # the whole system, from row 9 of the sheet (mat_func.system_other_emissions).
    assemblies["Whole system"] = [
        {
            "name": "Transport and end of life (Tally)",
            "quantity": 1,
            "unit": "item",
            "modules": {"A4": {"co2": float(inv["A4"][9])}, "C4": {"co2": float(inv["EOL"][9])}},
        }
    ]
    doc = {
        "schema": "dlca.building_inventory",
        "schema_version": 3,
        "name": f"Thesis Chapter 4: {title} structural system",
        "study_period": 60,
        "assemblies": [{"name": n, "materials": m} for n, m in assemblies.items()],
    }
    BuildingInventory.model_validate(doc)  # raises if the file would be refused
    path = outdir / f"{system}.json"
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    print("wrote", path)
