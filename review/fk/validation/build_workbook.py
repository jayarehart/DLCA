"""Build an Excel workbook: thesis (AR5) vs DLCA with parameters="AR5".

Each thesis emission series (as exported by export_thesis.py) goes through
dlca.assess(parameters="AR5", horizon=100). Results are put next to the
thesis's own results, per scenario and per material.

    uv run --with openpyxl python review/fk/validation/build_workbook.py \
        review/fk/validation/data/thesis_ch4_single.csv \
        review/fk/validation/data/thesis_vs_dlca_AR5.xlsx
"""

import sys

import numpy as np
import pandas as pd

import dlca

src, out = sys.argv[1], sys.argv[2]
d = pd.read_csv(src)

# thesis column -> (DLCA getter, label, unit)
Q = {
    "co2_radfor": (lambda r: r.forcing.co2, "CO2 instantaneous radiative forcing", "W/m2"),
    "irf_all": (
        lambda r: r.forcing.total_integrated,
        "Integrated radiative forcing (IRF)",
        "W-yr/m2",
    ),
    "lca_dyn": (lambda r: r.gwi.dynamic, "GWIdyn", "kg CO2e"),
    "lca_static": (lambda r: r.gwi.static, "GWIstatic", "kg CO2e"),
    "temp_change": (lambda r: r.temperature.total, "Temperature change", "K"),
}
DLCA_NAME = {
    "co2_radfor": "forcing.co2",
    "irf_all": "forcing.total_integrated",
    "lca_dyn": "gwi.dynamic",
    "lca_static": "gwi.static",
    "temp_change": "temperature.total",
}
THESIS_NAME = {
    "co2_radfor": "irf_df['CO2_radfor']",
    "irf_all": "irf_df['IRF_all']",
    "lca_dyn": "equiv_df['LCA_dyn']",
    "lca_static": "equiv_df['LCA_static']",
    "temp_change": "temp_change_df['temp_change']",
}

# --- run DLCA on every material series -------------------------------------
parts = []
meta = None
for (scen, mat), g in d.groupby(["scenario", "material"], sort=False):
    g = g.sort_values("year").reset_index(drop=True)
    r = dlca.assess(
        {"co2": g.co2.to_numpy(), "ch4": g.ch4.to_numpy(), "n2o": g.n2o.to_numpy()},
        parameters="AR5",
        horizon=100,
    )
    meta = meta or (r.dlca_version, r.parameter_set, r.parameter_fingerprint)
    row = pd.DataFrame({"scenario": scen, "material": mat, "year": g.year, "co2_input_kg": g.co2})
    for q, (get, _, _) in Q.items():
        row[f"{q}_thesis"] = g[q].to_numpy()
        row[f"{q}_dlca"] = np.asarray(get(r), dtype=float)
    parts.append(row)
mat_df = pd.concat(parts, ignore_index=True)


def add_diffs(df):
    for q in Q:
        t, n = df[f"{q}_thesis"], df[f"{q}_dlca"]
        df[f"{q}_absdiff"] = n - t
        df[f"{q}_reldiff"] = np.where(t != 0, (n - t) / t.abs().where(t != 0, 1), 0.0)
    return df


sys_df = (
    mat_df.drop(columns="material").groupby(["scenario", "year"], sort=False).sum().reset_index()
)
sys_df = add_diffs(sys_df)
mat_df = add_diffs(mat_df)

# --- summary at reading years ----------------------------------------------
YEARS = [20, 60, 61, 100, 200, 500]
summ = []
for scen, g in sys_df.groupby("scenario", sort=False):
    g = g.set_index("year")
    for q, (_, label, unit) in Q.items():
        for y in YEARS:
            t, n = g.at[y, f"{q}_thesis"], g.at[y, f"{q}_dlca"]
            summ.append(
                {
                    "Scenario": scen,
                    "Quantity": label,
                    "Unit": unit,
                    "Year": y,
                    "Thesis (AR5)": t,
                    "DLCA (AR5)": n,
                    "DLCA - thesis": n - t,
                    "Relative difference": (n - t) / abs(t) if t else 0.0,
                }
            )
summ = pd.DataFrame(summ)

# carbonation effect per system, as in thesis Figs 4-7 to 4-9 (IRF, W-yr/m2)
carb = []
piv = sys_df.set_index(["scenario", "year"])
for system in ("timber", "steel", "concrete"):
    for y in (20, 100, 500):
        row = {"System": system, "Year": y}
        for who in ("thesis", "dlca"):
            nc = piv.at[(f"{system}_nocarb", y), f"irf_all_{who}"]
            c = piv.at[(f"{system}_carb", y), f"irf_all_{who}"]
            row[f"IRF no carbonation ({who})"] = nc
            row[f"IRF with carbonation ({who})"] = c
            row[f"Reduction ({who})"] = 1 - c / nc
        carb.append(row)
carb = pd.DataFrame(carb)

# worst differences
worst = []
for q, (_, label, unit) in Q.items():
    worst.append(
        {
            "Quantity": label,
            "Unit": unit,
            "Thesis field": THESIS_NAME[q],
            "DLCA field": DLCA_NAME[q],
            "Largest |DLCA - thesis|, any material, any year": mat_df[f"{q}_absdiff"].abs().max(),
            "Largest |relative difference|, system totals, years 1-500": sys_df.loc[
                sys_df.year > 0, f"{q}_reldiff"
            ]
            .abs()
            .max(),
        }
    )
worst = pd.DataFrame(worst)

readme = [
    (
        "What this is",
        "Khajah (2023) thesis Chapter 4 structural systems, computed twice: by the "
        "thesis code (AR5 parameters, Cooper et al. port) and by the DLCA package with "
        'parameters="AR5". Both use the SAME yearly emission series, the one the thesis code '
        "built, so only the climate engines are compared.",
    ),
    (
        "Thesis source",
        "DLCA-Transparency-main, DLCA_package/case_study/mat_func.py (unchanged), "
        "scenario lists as in timber_system.py, steel_system.py, concrete_system.py and their "
        "*_no_carb.py versions. TH = 100.",
    ),
    (
        "Thesis end-of-life timing",
        "The commented-out 'edit' MatEmissionsTiming (C only in year 60). "
        "This version reproduces the thesis Figures 4-7 and 4-8 "
        "(5.8 % / 3.7 % / 5.1 % at year 100). "
        "The version active in the repo assigns C to each of years 60-74 "
        "and does not reproduce the thesis.",
    ),
    (
        "DLCA source",
        f"dlca {meta[0]}, branch review-fk at commit e5dc8b7 (before v1.0.0rc1); "
        f"parameter set {meta[1]}, fingerprint {meta[2]}.",
    ),
    (
        "DLCA call",
        "dlca.assess({'co2', 'ch4', 'n2o'}, parameters='AR5', horizon=100) per material; "
        "system = sum of materials (the engine is linear).",
    ),
    (
        "Not compared here",
        "DLCA's inventory layer (EN 15978 timing, Gaussian biogenic uptake, "
        "Lagerblad carbonation). That is step 2, where differences are expected.",
    ),
    (
        "Sheets",
        "Summary: system totals at years 20, 60, 61, 100, 200, 500. "
        "Carbonation effect: thesis Figs 4-7 to 4-9 from both codes. Max differences: worst case "
        "per quantity. <scenario> sheets: system totals for every year 0-500. Materials: every "
        "material, every year.",
    ),
    ("Relative difference", "(DLCA - thesis) / |thesis|; 0 where the thesis value is 0."),
    (
        "Data",
        "Contains the thesis Chapter 4 inventory results. The workbook is written to "
        "data/, which is gitignored.",
    ),
]
readme = pd.DataFrame(readme, columns=["Item", "Note"])

# --- write -------------------------------------------------------------------
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

HEAD = PatternFill("solid", fgColor="DDE7F0")


def style(ws, widths=None, sci_cols=(), pct_cols=(), wrap=False):
    ws.freeze_panes = "A2"
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = HEAD
        c.alignment = Alignment(wrap_text=True, vertical="top")
    for i, _ in enumerate(ws.iter_cols(min_row=1, max_row=1), start=1):
        letter = get_column_letter(i)
        ws.column_dimensions[letter].width = (widths or {}).get(i, 16)
    for row in ws.iter_rows(min_row=2):
        for c in row:
            h = ws.cell(1, c.column).value
            if h in sci_cols or (isinstance(h, str) and any(h.endswith(s) for s in sci_cols)):
                c.number_format = "0.000000E+00"
            if h in pct_cols:
                c.number_format = "0.00%"
            if wrap:
                c.alignment = Alignment(wrap_text=True, vertical="top")


def nice_cols(df):
    ren = {"co2_input_kg": "CO2 emitted that year [kg] (input)"}
    for q, (_, label, unit) in Q.items():
        ren[f"{q}_thesis"] = f"{label} [{unit}] thesis"
        ren[f"{q}_dlca"] = f"{label} [{unit}] DLCA"
        ren[f"{q}_absdiff"] = f"{label} [{unit}] DLCA - thesis"
        ren[f"{q}_reldiff"] = f"{label} relative difference"
    return df.rename(columns=ren)


with pd.ExcelWriter(out, engine="openpyxl") as xw:
    readme.to_excel(xw, sheet_name="README", index=False)
    style(xw.sheets["README"], {1: 26, 2: 120}, wrap=True)

    summ.to_excel(xw, sheet_name="Summary", index=False)
    style(
        xw.sheets["Summary"],
        {1: 17, 2: 36, 3: 10, 4: 7},
        sci_cols=("Thesis (AR5)", "DLCA (AR5)", "DLCA - thesis", "Relative difference"),
    )

    carb.to_excel(xw, sheet_name="Carbonation effect", index=False)
    style(
        xw.sheets["Carbonation effect"],
        {1: 11, 2: 7},
        sci_cols=tuple(c for c in carb.columns if c.startswith("IRF")),
        pct_cols=tuple(c for c in carb.columns if c.startswith("Reduction")),
    )

    worst.to_excel(xw, sheet_name="Max differences", index=False)
    style(
        xw.sheets["Max differences"],
        {1: 36, 2: 10, 3: 30, 4: 26, 5: 26, 6: 26},
        sci_cols=tuple(worst.columns[4:]),
    )

    order = ["year", "co2_input_kg"] + [
        f"{q}_{s}" for q in Q for s in ("thesis", "dlca", "absdiff", "reldiff")
    ]
    for scen, g in sys_df.groupby("scenario", sort=False):
        nice_cols(g[order]).to_excel(xw, sheet_name=scen, index=False)
        style(
            xw.sheets[scen],
            {1: 6},
            sci_cols=("thesis", "DLCA", "DLCA - thesis", "difference", "(input)"),
        )

    nice_cols(mat_df[["scenario", "material"] + order]).to_excel(
        xw, sheet_name="Materials", index=False
    )
    xw.sheets["Materials"].freeze_panes = "D2"
    for c in xw.sheets["Materials"][1]:
        c.font = Font(bold=True)
        c.fill = HEAD
        c.alignment = Alignment(wrap_text=True, vertical="top")

print("wrote", out)
print(worst.to_string(index=False))
print(carb.to_string(index=False))
