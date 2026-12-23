"""Convert the thesis Study 1 material inventory (CSV) into DLCA input JSON.

Reads material_ghg_inventory_2_2.csv (Khajah 2023, Chapter 2: kg of each gas
per kg of material, Ecoinvent v3) and writes tests/data/study1/study1_materials.json,
a `BuildingInventory` (schema "dlca.building_inventory", version 3) with 1 kg
of each of the 12 materials. See tests/data/study1/README.md.

All CH4 goes under `ch4` (the CSV's total `kgCH4`), as in the thesis
(`fossil_CH4 = False`). The optional `ch4_fossil` key is not used.

The file is validated with `BuildingInventory` before it is written.

    uv run python review/fk/study1/csv_to_inventory.py \
        PATH/TO/material_ghg_inventory_2_2.csv tests/data/study1
"""

import json
import sys
from pathlib import Path

import pandas as pd

from dlca.inventory import BuildingInventory

csv_path, outdir = Path(sys.argv[1]).expanduser(), Path(sys.argv[2])
outdir.mkdir(parents=True, exist_ok=True)

# CSV name -> material name in the JSON. The suffix of the CSV name is the
# thesis group, used as the assembly.
NAMES = {
    "Steel(reinforcing)_structure": "Steel",
    "concrete_25_Mpa_carb_structure": "Concrete",
    "GLT_bio_structure": "Glulam",
    "engineered_bamboo_bio_structure": "Bamboo",
    "OSB_bio_structure": "OSB",
    "mineral_plaster_finishing": "Mineral plaster",
    "gypsum_plasterboard_finishing": "Gypsum board",
    "ceramic_tiles_finishing": "Ceramic tiles",
    "solid_hardwood_bio_finishing": "Solid wood",
    "clay_plaster_finishing": "Clay plaster",
    "straw_bio_insulation": "Straw",
    "hemp_fibers_bio_insulation": "Hemp fibres",
}

# The thesis concrete: 1 kg of 25 MPa concrete, 282 kg/m3 Portland cement,
# density 2400 kg/m3, a cube of 74.7 mm carbonating indoors on its four sides.
SIDE = 0.0746900791  # m
CARBONATION = {
    "strength_class": "25-35",  # 25 MPa is on the edge of "15-25" and "25-35"
    "cement": 282.0,  # kg Portland cement per m3 of concrete
    "surfaces": [{"area": 4 * SIDE**2, "exposure": "indoors", "cover": "none"}],  # m2 per kg
    # Required by the schema. Study 1 stops at B1; crushed to 100 mm pieces.
    "end_of_life": {"radius": 50.0},
    "volume": 1 / 2400,  # m3 per kg (required because the unit is kg)
}


def material(row):
    m = {
        "name": NAMES[row["Name"]],
        "quantity": 1.0,
        "unit": "kg",
        "modules": {
            "A1-A3": {
                "co2": float(row["kgCO2"]),
                "ch4": float(row["kgCH4"]),
                "n2o": float(row["kgN2O"]),
            }
        },
    }
    if "_bio_" in row["Name"]:
        rotation = int(row["Rotation Period"])  # the schema wants a whole number
        if rotation >= 2:
            m["biogenic"] = {
                "co2": float(row["kg CO2e/kg"]),
                "regrowth": "gaussian",
                "rotation": rotation,
            }
        else:  # annual crop: no Gaussian under 2 years, so all uptake in year 0
            m["biogenic"] = {"co2": float(row["kg CO2e/kg"]), "regrowth": "instant"}
    if "_carb_" in row["Name"]:
        m["carbonation"] = CARBONATION
    return m


rows = pd.read_csv(csv_path, encoding="utf-8-sig")
assemblies = {}
for _, row in rows.iterrows():
    group = row["Name"].rsplit("_", 1)[-1].capitalize()
    assemblies.setdefault(group, []).append(material(row))
doc = {
    "schema": "dlca.building_inventory",
    "schema_version": 3,
    "name": "Thesis Study 1: 1 kg of each material",
    "study_period": 60,
    "assemblies": [{"name": a, "materials": ms} for a, ms in assemblies.items()],
}
BuildingInventory.model_validate(doc)  # raises if the file would be refused
path = outdir / "study1_materials.json"
path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
print("wrote", path)
