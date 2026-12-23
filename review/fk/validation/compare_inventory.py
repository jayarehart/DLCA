"""Step 2, inventory check: thesis Ch 4 systems as DLCA inventories, run by DLCA.

DLCA builds the yearly emissions itself here (EN 15978 timing, Gaussian
biogenic uptake, Lagerblad carbonation) from the JSON files written by
make_inventories.py, and assess_building() runs them with AR5. The results are
compared with the thesis results (thesis_ch4_single.csv), material by
material, so each difference can be traced to one cause. The new sheets are
added to the workbook made by build_workbook.py.

    uv run --with openpyxl python review/fk/validation/compare_inventory.py \
        review/fk/validation/data/thesis_ch4_single.csv \
        review/fk/validation/data/inventories \
        review/fk/validation/data/thesis_vs_dlca_AR5.xlsx
"""

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from dlca.inventory import BuildingInventory, assess_building, timeline

csv, invdir, xlsx = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
YEARS = 501  # thesis series: years 0..500
d = pd.read_csv(csv)

CONC = {
    "5000-00": "Concrete 5000 psi, 0% SCM",
    "6000-00": "Concrete 6000 psi, 0% SCM",
    "5000-30-FA": "Concrete 5000 psi, 30% fly ash (foundation)",
    "6000-30-FA": "Concrete 6000 psi, 30% fly ash",
    "6000-30-FA_sub": "Concrete 6000 psi, 30% fly ash (foundation)",
}
KEY = {
    "Glulam": ("Wood", "Glulam"),
    "Plywood": ("Wood", "Plywood"),
    "Steel": ("Steel", "Steel"),
    "CMU": ("Concrete", "CMU"),
    "Mortar": ("Concrete", "Mortar"),
    "Other": ("Whole building", "A4 and end of life (Tally)"),
}
KEY.update({k: ("Concrete", v) for k, v in CONC.items()})
CAUSE = {
    "Glulam": "Biogenic uptake: Gaussian sampled (thesis) vs integrated + renormalised (DLCA)",
    "Plywood": "Biogenic uptake: Gaussian sampled (thesis) vs integrated + renormalised (DLCA)",
    "Steel": "None expected (A1-A3 in year 0 only)",
    "CMU": "None expected (A1-A3 in year 0 only)",
    "Mortar": "None expected (A1-A3 in year 0 only)",
    "Other": "End-of-life year: 60 (thesis) vs 61 (DLCA)",
}
for k in CONC:
    CAUSE[k] = "Carbonation (carb runs): thesis CH+CSH model vs Lagerblad; stockpile year 60 vs 61"

with open(invdir / "mapping.json") as f:
    mapping = pd.DataFrame(json.load(f), columns=["Item", "Thesis", "DLCA input"])

totals, per_mat, carb_rows, results = [], [], [], {}
for path in sorted(invdir.glob("*_*.json")):
    scen = path.stem
    bi = BuildingInventory.model_validate_json(path.read_text())
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # sliding cut-off warning; sliding is not compared
        br = assess_building(bi, parameters="AR5", horizon=100, years=YEARS)
        tl = timeline(bi, horizon=100, years=YEARS)
    results[scen] = br
    th = d[d.scenario == scen]
    tsys = th.groupby("year")[["irf_all", "lca_dyn", "lca_static", "temp_change"]].sum()
    tot = br.total
    new = {
        "irf_all": tot.forcing.total_integrated,
        "lca_dyn": tot.gwi.dynamic,
        "lca_static": tot.gwi.static,
        "temp_change": tot.temperature.total,
    }
    labels = {
        "irf_all": ("Integrated radiative forcing (IRF)", "W-yr/m2"),
        "lca_dyn": ("GWIdyn", "kg CO2e"),
        "lca_static": ("GWIstatic", "kg CO2e"),
        "temp_change": ("Temperature change", "K"),
    }
    for q, series in new.items():
        for y in (20, 60, 61, 62, 100, 200, 500):
            t, n = tsys.at[y, q], float(np.asarray(series)[y])
            totals.append(
                {
                    "Scenario": scen,
                    "Quantity": labels[q][0],
                    "Unit": labels[q][1],
                    "Year": y,
                    "Thesis (AR5)": t,
                    "DLCA inventory (AR5)": n,
                    "DLCA - thesis": n - t,
                    "Relative difference": (n - t) / abs(t),
                }
            )

    parts = tl.parts
    for label, g in th.groupby("material", sort=False):
        g = g.sort_values("year")
        key = KEY[label]
        m = br.by_material[key]
        dl_co2 = sum(np.asarray(s["co2"]) for (a, mm, _), s in parts.items() if (a, mm) == key)
        row = {
            "Scenario": scen,
            "Thesis material": label,
            "DLCA material": f"{key[0]} / {key[1]}",
            "Expected cause of any difference": CAUSE[label],
        }
        for y in (20, 100, 500):
            t, n = g.lca_dyn.iloc[y], float(np.asarray(m.gwi_dynamic)[y])
            row[f"GWIdyn y{y} thesis"] = t
            row[f"GWIdyn y{y} DLCA"] = n
            row[f"GWIdyn y{y} DLCA - thesis"] = n - t
        row["Net CO2 over years 0-500, thesis [kg]"] = g.co2.sum()
        row["Net CO2 over years 0-500, DLCA [kg]"] = float(dl_co2.sum())
        per_mat.append(row)

        # carbonation uptake, concrete in carbonation runs
        if scen.endswith("_carb") and label in CONC:
            nc = d[
                (d.scenario == scen.replace("_carb", "_nocarb")) & (d.material == label)
            ].sort_values("year")
            up = g.co2.to_numpy() - nc.co2.to_numpy()  # negative = uptake
            dl_use = np.asarray(
                parts.get(key + ("carbonation-uptake",), {"co2": np.zeros(YEARS)})["co2"]
            )
            dl_eol = np.asarray(
                parts.get(key + ("carbonation-eol",), {"co2": np.zeros(YEARS)})["co2"]
            )
            a13 = g.co2.iloc[0]
            carb_rows.append(
                {
                    "Scenario": scen,
                    "Concrete": label,
                    "A1-A3 CO2 [kg]": a13,
                    "In use, thesis [kg CO2] (years 1-59)": -up[1:60].sum(),
                    "In use, DLCA Lagerblad [kg CO2] (years 1-60)": -dl_use[1:61].sum(),
                    "End of life, thesis [kg CO2] (year 60)": -up[60],
                    "End of life, DLCA Lagerblad [kg CO2] (year 61)": -dl_eol[61:].sum(),
                    "Total uptake, thesis [kg CO2]": -up.sum(),
                    "Total uptake, DLCA [kg CO2]": -(dl_use.sum() + dl_eol.sum()),
                    "Uptake / A1-A3, thesis": -up.sum() / a13,
                    "Uptake / A1-A3, DLCA": -(dl_use.sum() + dl_eol.sum()) / a13,
                    "DLCA / thesis uptake": (dl_use.sum() + dl_eol.sum()) / up.sum(),
                }
            )

totals = pd.DataFrame(totals)
per_mat = pd.DataFrame(per_mat)
carb_df = pd.DataFrame(carb_rows)

eff = []
for system in ("timber", "steel", "concrete"):
    for y in (20, 100, 500):
        row = {"System": system, "Year": y}
        for who in ("thesis", "DLCA inventory"):
            if who == "thesis":
                s = d.groupby(["scenario", "year"]).irf_all.sum()
                nc, c = s[(f"{system}_nocarb", y)], s[(f"{system}_carb", y)]
            else:
                nc = float(
                    np.asarray(results[f"{system}_nocarb"].total.forcing.total_integrated)[y]
                )
                c = float(np.asarray(results[f"{system}_carb"].total.forcing.total_integrated)[y])
            row[f"IRF no carbonation ({who})"] = nc
            row[f"IRF with carbonation ({who})"] = c
            row[f"Reduction ({who})"] = 1 - c / nc
        eff.append(row)
eff = pd.DataFrame(eff)

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 30)
print(eff.to_string(index=False))
print(
    carb_df[
        [
            "Scenario",
            "Concrete",
            "Total uptake, thesis [kg CO2]",
            "Total uptake, DLCA [kg CO2]",
            "Uptake / A1-A3, thesis",
            "Uptake / A1-A3, DLCA",
        ]
    ].to_string(index=False)
)
print(
    per_mat[
        [
            "Scenario",
            "Thesis material",
            "GWIdyn y100 thesis",
            "GWIdyn y100 DLCA",
            "GWIdyn y100 DLCA - thesis",
        ]
    ].to_string(index=False)
)

# --- add to the workbook -----------------------------------------------------
from openpyxl import load_workbook  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

NEW = {
    "S2 Inventory mapping": mapping,
    "S2 System totals": totals,
    "S2 Carbonation effect": eff,
    "S2 Carbonation uptake": carb_df,
    "S2 By material": per_mat,
}
with pd.ExcelWriter(xlsx, engine="openpyxl", mode="a", if_sheet_exists="replace") as xw:
    for name, df in NEW.items():
        df.to_excel(xw, sheet_name=name, index=False)

wb = load_workbook(xlsx)
HEAD = PatternFill("solid", fgColor="F3E3C3")
for name, df in NEW.items():
    ws = wb[name]
    ws.freeze_panes = "A2"
    for i, col in enumerate(df.columns, start=1):
        c = ws.cell(1, i)
        c.font, c.fill = Font(bold=True), HEAD
        c.alignment = Alignment(wrap_text=True, vertical="top")
        wide = name == "S2 Inventory mapping" or col.startswith("Expected")
        ws.column_dimensions[get_column_letter(i)].width = 60 if wide else 18
        if df[col].dtype.kind == "f":
            fmt = (
                "0.00%"
                if (
                    "Reduction" in col
                    or "/ A1-A3" in col
                    or col == "Relative difference"
                    or col == "DLCA / thesis uptake"
                )
                else "0.000000E+00"
            )
            for r in range(2, ws.max_row + 1):
                ws.cell(r, i).number_format = fmt
    if name == "S2 Inventory mapping":
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
# put the step 2 sheets right after the step 1 overview sheets
order = [s for s in wb.sheetnames if not s.startswith("S2 ")]
pos = order.index("Max differences") + 1
wb._sheets = [wb[s] for s in order[:pos] + list(NEW) + order[pos:]]
readme = wb["README"]
readme.append(
    [
        "Step 2 (S2 sheets)",
        "The thesis Chapter 4 systems written as DLCA BuildingInventory JSON "
        "(data/inventories/*.json, made by make_inventories.py) and run by DLCA itself: "
        "assess_building(parameters='AR5', horizon=100, years=501). DLCA builds the yearly "
        "emissions with its own models: end of life in year 61, Gaussian uptake integrated per "
        "year, Lagerblad (2005) carbonation. Compared with the thesis results material by "
        "material.",
    ]
)
readme.cell(readme.max_row, 2).alignment = Alignment(wrap_text=True, vertical="top")
wb.save(xlsx)
print("updated", xlsx)
