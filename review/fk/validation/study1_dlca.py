"""Thesis Study 1 (Khajah 2023, Chapter 2) run in the DLCA package.

1 kg of each of the 12 materials of material_ghg_inventory_2_2.csv, written as
one DLCA `BuildingInventory` (schema version 3): A1-A3 in year 0, biogenic
regrowth for the bio-based materials, and Lagerblad carbonation (in use) for
the 25 MPa concrete. The thesis scope is A1-A3 + B1, so the end-of-life
stockpile carbonation that the DLCA schema requires is dropped from the
per-material results (it is reported separately).

Three DLCA runs:

- ``AR5, CH4 as thesis``: AR5, all CH4 as non-fossil ``ch4`` (the thesis
  ``fossil_CH4=False``). Comparable with the thesis.
- ``AR5, CH4 split``: AR5, ``kgCH4_fossil`` as ``ch4_fossil``, the rest as ``ch4``.
- ``AR6, CH4 split``: as above with DLCA's default parameter set.

Usage (DLCA environment):

    uv run --with openpyxl python study1_dlca.py \
        ~/DLCA-Transparency-main/DLCA_package/materials/material_ghg_inventory_2_2.csv \
        data/thesis_study1.csv data/thesis_study1_carbonation.csv \
        data/inventories data/study1_dlca.xlsx
"""

import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

import dlca
from dlca.inventory import BuildingInventory, assess_building, timeline

csv_path, thesis_csv, thesis_carb_csv, invdir, out_xlsx = map(Path, sys.argv[1:6])
invdir.mkdir(parents=True, exist_ok=True)

YEARS = 501  # years 0..500, as the thesis AnalysisPeriod(0, 500)
H = 100
READ_YEARS = (20, 100, 500)
SIDE = 0.0746900791  # m, the thesis 1 kg cube
DENSITY = 2400.0

# Thesis CSV name -> (assembly, DLCA material name, Table 2-4 name)
NAMES = {
    "Steel(reinforcing)_structure": ("Structure", "Steel, reinforcing", "Steel"),
    "concrete_25_Mpa_carb_structure": ("Structure", "Concrete 25 MPa", "Concrete"),
    "GLT_bio_structure": ("Structure", "Glulam", "Glulam"),
    "engineered_bamboo_bio_structure": ("Structure", "Engineered bamboo", "Engineered bamboo"),
    "OSB_bio_structure": ("Structure", "OSB", "OSB"),
    "mineral_plaster_finishing": ("Finishing", "Mineral plaster", "Mineral plaster"),
    "gypsum_plasterboard_finishing": ("Finishing", "Gypsum plasterboard", "Gypsum plasterboard"),
    "ceramic_tiles_finishing": ("Finishing", "Ceramic tiles", "Ceramic tiles"),
    "solid_hardwood_bio_finishing": ("Finishing", "Solid hardwood", "Solid wood"),
    "clay_plaster_finishing": ("Finishing", "Clay plaster", "Clay plaster"),
    "straw_bio_insulation": ("Insulation", "Straw", "Straw"),
    "hemp_fibers_bio_insulation": ("Insulation", "Hemp fibres", "Hemp fibers"),
}
# Thesis Table 2-4 as printed (GWIdyn,100 ; GWIstatic,100), kg CO2e/kg.
TABLE_2_4 = {
    "Steel": (2.43, 2.43),
    "Concrete": (0.16, 0.16),
    "Glulam": (-0.17, -0.47),
    "Engineered bamboo": (-0.51, -0.55),
    "OSB": (-0.27, -0.57),
    "Mineral plaster": (0.67, 0.67),
    "Gypsum plasterboard": (0.33, 0.33),
    "Ceramic tiles": (0.48, 0.48),
    "Solid wood": (-1.15, -1.72),
    "Clay plaster": (0.03, 0.03),
    "Straw": (-1.35, -1.36),
    "Hemp fibers": (-1.39, -1.40),
}

inv = pd.read_csv(csv_path, encoding="utf-8-sig")


def material(row: pd.Series, split_ch4: bool) -> tuple[str, dict, list]:
    asm, name, _ = NAMES[row["Name"]]
    if split_ch4:
        gases = {
            "co2": row["kgCO2"],
            "ch4": row["kgCH4"] - row["kgCH4_fossil"],
            "ch4_fossil": row["kgCH4_fossil"],
            "n2o": row["kgN2O"],
        }
    else:
        gases = {"co2": row["kgCO2"], "ch4": row["kgCH4"], "n2o": row["kgN2O"]}
    m = {
        "name": name,
        "quantity": 1.0,
        "unit": "kg",
        "modules": {"A1-A3": {k: float(v) for k, v in gases.items()}},
    }
    notes = [
        (
            "A1-A3",
            "kgCO2, kgCH4, kgN2O in year 0",
            "modules.A1-A3: co2, " + ("ch4 + ch4_fossil" if split_ch4 else "ch4") + ", n2o",
        )
    ]
    if "bio" in row["Name"]:
        rot = float(row["Rotation Period"])
        if rot >= 2:
            m["biogenic"] = {
                "co2": float(row["kg CO2e/kg"]),
                "regrowth": "gaussian",
                "rotation": int(rot),
            }
            notes.append(
                (
                    "Biogenic",
                    f"Cherubini, rotation {rot:g} yr, {row['kg CO2e/kg']} kg CO2/kg",
                    f"biogenic gaussian, rotation {int(rot)}",
                )
            )
        else:
            m["biogenic"] = {"co2": float(row["kg CO2e/kg"]), "regrowth": "instant"}
            notes.append(
                (
                    "Biogenic",
                    f"rotation {rot:g} yr: all uptake in year 1",
                    "biogenic instant: all uptake in year 0 (gaussian needs rotation >= 2)",
                )
            )
    if "carb" in row["Name"]:
        m["carbonation"] = {
            "strength_class": "25-35",
            "cement": 282.0,
            "surfaces": [{"area": 4 * SIDE**2, "exposure": "indoors", "cover": "none"}],
            "end_of_life": {"radius": 50.0, "years": 1},
            "volume": 1 / DENSITY,
        }
        notes.append(
            (
                "Carbonation",
                "Souto-Martinez CH+CSH; cube 74.7 mm, 4 side faces, XC I, 800 ppm; "
                "cement entered as 282/2400",
                "Lagerblad: 25-35 MPa, 282 kg/m3 cement, 4 x 0.00558 m2 indoors, no cover, "
                "volume 1/2400 m3; stockpile radius 50 mm (dropped: out of scope)",
            )
        )
    return asm, m, [(name, *n) for n in notes]


def inventory(split_ch4: bool):
    assemblies: dict[str, list] = {}
    notes = []
    for _, row in inv.iterrows():
        asm, m, n = material(row, split_ch4)
        assemblies.setdefault(asm, []).append(m)
        notes += n
    doc = {
        "schema": "dlca.building_inventory",
        "schema_version": 3,
        "name": "Thesis Study 1: 1 kg of each material",
        "study_period": 60,
        "assemblies": [{"name": a, "materials": ms} for a, ms in assemblies.items()],
    }
    return BuildingInventory.model_validate(doc), notes


RUNS = {
    "AR5, CH4 as thesis": ("AR5", False),
    "AR5, CH4 split": ("AR5", True),
    "AR6, CH4 split": ("AR6", True),
}
SCOPE_DROP = {"carbonation-eol"}

results = {}  # run -> material name -> dict of series
eol_rows, check_rows, mapping_rows = [], [], []
for run, (pset, split) in RUNS.items():
    bi, notes = inventory(split)
    fname = "study1_materials" + ("_ch4split" if split else "") + ".json"
    (invdir / fname).write_text(bi.model_dump_json(indent=2))
    if not split:
        mapping_rows = notes
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # sliding cut-off warning; sliding not reported
        br = assess_building(bi, parameters=pset, horizon=H, years=YEARS)
        tl = timeline(bi, horizon=H, years=YEARS)
    results[run] = {}
    for (asm, mat), row in br.by_material.items():
        parts = {k: v for k, v in tl.parts.items() if k[:2] == (asm, mat)}
        scoped = {
            g: sum(np.asarray(s[g]) for k, s in parts.items() if k[2] not in SCOPE_DROP)
            for g in ("co2", "ch4", "ch4_fossil", "n2o")
        }
        r = dlca.assess(scoped, parameters=pset, horizon=H)
        per_gas = {}
        for g in ("co2", "ch4", "ch4_fossil", "n2o"):
            rg = dlca.assess({g: scoped[g]}, parameters=pset, horizon=H)
            per_gas[g] = (
                np.asarray(rg.forcing.total_integrated),
                np.asarray(rg.temperature.total),
                np.asarray(rg.gwi.dynamic),
            )
        results[run][mat] = {
            "assembly": asm,
            "emissions": scoped,
            "parts": parts,
            "irf": np.asarray(r.forcing.total_integrated),
            "rf": np.asarray(r.forcing.total),
            "gwi_dyn": np.asarray(r.gwi.dynamic),
            "gwi_static": np.asarray(r.gwi.static),
            "temp": np.asarray(r.temperature.total),
            "per_gas": per_gas,
        }
        # Check: the per-material assess of the scoped timeline equals assess_building's row
        # for every material that has nothing dropped.
        if not any(k[2] in SCOPE_DROP for k in parts):
            full = np.asarray(row.gwi_dynamic)
            check_rows.append(
                {
                    "Run": run,
                    "Material": mat,
                    "Max |assess - assess_building| GWIdyn": float(
                        np.max(np.abs(full - results[run][mat]["gwi_dyn"]))
                    ),
                }
            )
        else:
            eol = parts[(asm, mat, "carbonation-eol")]
            eol_rows.append(
                {
                    "Run": run,
                    "Material": mat,
                    "Stockpile uptake, year 61 [kg CO2/kg]": float(np.asarray(eol["co2"]).sum()),
                    "GWIdyn y100 with stockpile [kg CO2e/kg]": float(
                        np.asarray(row.gwi_dynamic)[H]
                    ),
                    "GWIdyn y100 in scope (A1-A3 + B1) [kg CO2e/kg]": float(
                        results[run][mat]["gwi_dyn"][H]
                    ),
                }
            )

# ---- thesis ----
th = pd.read_csv(thesis_csv)
th["dlca_name"] = th["material"].map(lambda n: NAMES[n][1])
tcarb = pd.read_csv(thesis_carb_csv)

# ---- Summary (Table 2-4 style) ----
summary = []
for csv_name, (asm, mat, tname) in NAMES.items():
    g = th[th.material == csv_name].set_index("year")
    t24 = TABLE_2_4[tname]
    row = {
        "Material": mat,
        "Assembly": asm,
        "Table 2-4 GWIdyn,100": t24[0],
        "Thesis code GWIdyn,100": g.lca_dyn[H],
    }
    for run in RUNS:
        row[f"DLCA GWIdyn,100 ({run})"] = results[run][mat]["gwi_dyn"][H]
    row["Table 2-4 GWIstatic,100"] = t24[1]
    row["Thesis code GWIstatic,100"] = g.lca_static[H]
    for run in RUNS:
        row[f"DLCA GWIstatic,100 ({run})"] = results[run][mat]["gwi_static"][H]
    d = results["AR5, CH4 as thesis"][mat]
    row["% difference dyn vs static, thesis (1 - dyn/static)"] = 100 * (
        1 - g.lca_dyn[H] / g.lca_static[H]
    )
    row["% difference dyn vs static, DLCA AR5"] = 100 * (1 - d["gwi_dyn"][H] / d["gwi_static"][H])
    row["DLCA AR5 - thesis code, GWIdyn,100"] = d["gwi_dyn"][H] - g.lca_dyn[H]
    summary.append(row)
summary = pd.DataFrame(summary)

# ---- Thesis vs DLCA (AR5, CH4 as thesis) at the reading years ----
CAUSE = {
    "Steel, reinforcing": "none expected",
    "Mineral plaster": "none expected",
    "Gypsum plasterboard": "none expected",
    "Ceramic tiles": "none expected",
    "Clay plaster": "none expected",
    "Concrete 25 MPa": "carbonation: thesis ~0 (cement unit error + geometry bug) vs Lagerblad",
    "Glulam": "Gaussian regrowth: sampled pdf (thesis) vs integrated, renormalised (DLCA)",
    "Engineered bamboo": "Gaussian regrowth: sampled pdf vs integrated, renormalised",
    "OSB": "Gaussian regrowth: sampled pdf vs integrated, renormalised",
    "Solid hardwood": "Gaussian regrowth: sampled pdf vs integrated, renormalised",
    "Straw": "uptake year 1 (thesis, rotation 1) vs year 0 (DLCA instant)",
    "Hemp fibres": "uptake year 1 (thesis, rotation 1) vs year 0 (DLCA instant)",
}
QTY = {
    "irf": ("irf_all", "IRF", "W yr/m2"),
    "gwi_dyn": ("lca_dyn", "GWIdyn", "kg CO2e"),
    "gwi_static": ("lca_static", "GWIstatic", "kg CO2e"),
    "temp": ("temp_change", "Temperature change", "K"),
}
compare = []
for csv_name, (_, mat, _) in NAMES.items():
    g = th[th.material == csv_name].set_index("year")
    d = results["AR5, CH4 as thesis"][mat]
    for key, (tcol, label, unit) in QTY.items():
        tser, dser = g[tcol].to_numpy(), d[key]
        peak = np.max(np.abs(tser)) or 1.0
        row = {"Material": mat, "Quantity": label, "Unit": unit}
        for y in READ_YEARS:
            row[f"Thesis y{y}"] = tser[y]
            row[f"DLCA y{y}"] = dser[y]
            row[f"Rel. diff y{y}"] = (dser[y] - tser[y]) / abs(tser[y]) if tser[y] else np.nan
        row["Max |diff| / peak, years 0-500"] = float(np.max(np.abs(dser - tser)) / peak)
        row["Expected cause"] = CAUSE[mat]
        compare.append(row)
compare = pd.DataFrame(compare)

# ---- Contribution of gases (Fig 2-6, 2-7) ----
contrib = []
for run in RUNS:
    for csv_name, (_, mat, _) in NAMES.items():
        pg = results[run][mat]["per_gas"]
        for y in READ_YEARS:
            row = {"Run": run, "Material": mat, "Year": y}
            for gname, label in (
                ("co2", "CO2"),
                ("ch4", "CH4 (non-fossil)"),
                ("ch4_fossil", "CH4 fossil (incl. its CO2)"),
                ("n2o", "N2O"),
            ):
                row[f"IRF {label} [W yr/m2]"] = pg[gname][0][y]
            for gname, label in (
                ("co2", "CO2"),
                ("ch4", "CH4 (non-fossil)"),
                ("ch4_fossil", "CH4 fossil (incl. its CO2)"),
                ("n2o", "N2O"),
            ):
                row[f"Temp {label} [K]"] = pg[gname][1][y]
            if run == "AR5, CH4 as thesis":
                g = th[th.material == csv_name].set_index("year")
                row["Thesis IRF CO2"] = g.co2_irf[y]
                row["Thesis IRF CH4"] = g.ch4_irf[y]
                row["Thesis IRF N2O"] = g.n2o_irf[y]
                row["Thesis temp CO2"] = g.co2_temp[y]
                row["Thesis temp CH4"] = g.ch4_temp[y]
                row["Thesis temp N2O"] = g.n2o_temp[y]
            contrib.append(row)
contrib = pd.DataFrame(contrib)

# ---- Concrete carbonation ----
conc = results["AR5, CH4 as thesis"]["Concrete 25 MPa"]
dl_up = np.asarray(conc["parts"][("Structure", "Concrete 25 MPa", "carbonation-uptake")]["co2"])
carb = pd.DataFrame(
    {
        "Year": np.arange(1, 61),
        "Thesis depth x [mm]": 1000 * tcarb.depth_m,
        "DLCA depth k*sqrt(t) [mm]": 6.0 * np.sqrt(np.arange(1, 61)),
        "Thesis cumulative uptake, as run (cement 282/2400) [kg CO2/kg]": (
            tcarb.cumulative_uptake_as_run
        ),
        "Thesis cumulative uptake, cement 282 kg/m3 [kg CO2/kg]": (
            tcarb.cumulative_uptake_cement_282
        ),
        "DLCA cumulative uptake, Lagerblad [kg CO2/kg]": -np.cumsum(dl_up[1:61]),
    }
)
lagerblad_full = 0.75 * 282 * 0.65 * 44.01 / 56.077 / DENSITY

# ---- Series (AR5, CH4 as thesis) ----
series = []
for csv_name, (_, mat, _) in NAMES.items():
    g = th[th.material == csv_name].sort_values("year")
    d = results["AR5, CH4 as thesis"][mat]
    series.append(
        pd.DataFrame(
            {
                "Material": mat,
                "Year": g.year.to_numpy(),
                "Net CO2 thesis [kg]": g.co2.to_numpy(),
                "Net CO2 DLCA [kg]": d["emissions"]["co2"],
                "IRF thesis": g.irf_all.to_numpy(),
                "IRF DLCA": d["irf"],
                "GWIdyn thesis": g.lca_dyn.to_numpy(),
                "GWIdyn DLCA": d["gwi_dyn"],
                "GWIstatic thesis": g.lca_static.to_numpy(),
                "GWIstatic DLCA": d["gwi_static"],
                "Temp thesis [K]": g.temp_change.to_numpy(),
                "Temp DLCA [K]": d["temp"],
            }
        )
    )
series = pd.concat(series, ignore_index=True)

mapping = pd.DataFrame(mapping_rows, columns=["Material", "Item", "Thesis", "DLCA input"])
readme = pd.DataFrame(
    {
        "Item": [
            "What",
            "Thesis reference",
            "DLCA run",
            "Scope",
            "Positive control",
            "Carbonation",
            "Lagerblad full carbonation",
            "Files",
        ],
        "Note": [
            "Thesis Chapter 2 (Study 1): 1 kg of 12 materials, A1-A3 + B1, run in DLCA "
            f"{dlca.__dict__.get('__version__', '')}".strip(),
            "Thesis code (compare_cf.py loop) run unchanged: AnalysisPeriod(0, 500), TH = 100, "
            "AR5. It reproduces Table 2-4 to the printed digits, GWIstatic included: the "
            "Table 2-4 static column is the code's cumulative x GWP100 (AR5), not TRACI 2.1 "
            "as the text says.",
            "One BuildingInventory (data/inventories/study1_materials*.json); assess_building "
            "and timeline, "
            f"horizon {H}, years {YEARS}; each material re-assessed from its timeline parts with "
            "dlca.assess so the out-of-scope stockpile can be dropped.",
            "A1-A3 (year 0), biogenic uptake, carbonation in use (B1). The DLCA schema requires an "
            "end-of-life stockpile for carbonation; its year-61 uptake is dropped "
            "(sheet 'Out of scope').",
            "Steel and the four plasters/tiles (A1-A3 only) should match the thesis to "
            "rounding: see "
            "'Thesis vs DLCA' (Max |diff| / peak) and 'Checks'.",
            "Thesis concrete uptake is ~0 because compare_cf.py passes cement as 282/2400 "
            "(kg per kg) to a kg/m3 field (2,400x too small), and the REC geometry "
            "(L-2x)(W-2x)H is not clamped at x > L/2, "
            "so uptake reverses after year 16. See 'Concrete carbonation'.",
            f"0.75 x 282 x 0.65 x 44.01/56.077 / 2400 = {lagerblad_full:.5f} "
            "kg CO2 per kg concrete.",
            "Inputs and results are kept in data/ (gitignored).",
        ],
    }
)

with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    with pd.ExcelWriter(out_xlsx, engine="openpyxl") as xw:
        readme.to_excel(xw, sheet_name="README", index=False)
        summary.to_excel(xw, sheet_name="Summary (Table 2-4)", index=False)
        compare.to_excel(xw, sheet_name="Thesis vs DLCA", index=False)
        contrib.to_excel(xw, sheet_name="Gas contributions", index=False)
        carb.to_excel(xw, sheet_name="Concrete carbonation", index=False)
        pd.DataFrame(eol_rows).to_excel(xw, sheet_name="Out of scope", index=False)
        mapping.to_excel(xw, sheet_name="Inventory mapping", index=False)
        pd.DataFrame(check_rows).to_excel(xw, sheet_name="Checks", index=False)
        series.to_excel(xw, sheet_name="Series", index=False)

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 30)
print(summary.iloc[:, [0, 2, 3, 4, 5, 6, 7, 8, 9]].round(4).to_string(index=False))
print()
print(
    compare[compare.Quantity == "GWIdyn"][
        ["Material", "Thesis y100", "DLCA y100", "Rel. diff y100", "Max |diff| / peak, years 0-500"]
    ].to_string(index=False)
)
print()
print(
    compare[compare.Quantity == "IRF"][
        [
            "Material",
            "Rel. diff y20",
            "Rel. diff y100",
            "Rel. diff y500",
            "Max |diff| / peak, years 0-500",
        ]
    ].to_string(index=False)
)
print()
print(pd.DataFrame(eol_rows).to_string(index=False))
print("max check", pd.DataFrame(check_rows)["Max |assess - assess_building| GWIdyn"].max())
print(carb.iloc[[0, 4, 9, 15, 29, 59]].to_string(index=False))
print("wrote", out_xlsx)
