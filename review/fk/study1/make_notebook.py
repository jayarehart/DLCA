"""Write study1_materials.ipynb (cells only, no outputs).

python make_notebook.py study1_materials.ipynb

Then run the repository's hooks on it, which format the code cells (ruff) and
normalise the JSON (nbstripout), as for the committed copy:

    uv run pre-commit run --files review/fk/study1/study1_materials.ipynb
"""

import json
import sys
from pathlib import Path

out = Path(sys.argv[1])
cells = []


def md(s):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})


def code(s):
    cells.append(
        {
            "cell_type": "code",
            "metadata": {},
            "execution_count": None,
            "outputs": [],
            "source": s.strip("\n"),
        }
    )


md(r"""
# Study 1: twelve materials, as a DLCA user

This notebook repeats Study 1 of Khajah (2023), Chapter 2, with the DLCA
package only. One kilogram of each of 12 construction materials is assessed
over modules A1–A3 (product stage, year 0) and B1 (carbon taken up during use):
biogenic regrowth for the bio-based materials and carbonation for concrete.
It reads the global warming impact (GWI), the integrated radiative forcing
and the temperature change at years 20, 100 and 500, and the contribution
of each gas, with the IPCC AR5 parameter set.

It follows the layout of [tutorial 1](../../../docs/tutorials/01_material.ipynb)
and is written as a user would work: starting from the tutorials, the
[inputs page](../../../docs/inputs.md) and the error messages, without reading
the package's source. Where that was not enough, a **User note** says what was
missing; the last section collects them.

!!! note "Thesis data, not illustrative"
    The input is [`tests/data/study1/study1_materials.json`](../../../tests/data/study1/README.md),
    a DLCA `BuildingInventory` made from the thesis inventory
    `material_ghg_inventory_2_2.csv` (Ecoinvent v3) by `csv_to_inventory.py`.
    Its README gives the mapping and hand totals. All runs use the AR5
    parameter set, as the thesis did. DLCA has no plotting function (the
    tutorials draw their own), so the figures here are drawn with
    matplotlib in the style of the thesis scripts (`agwp_multiple_graphs.py`,
    `materials_graph_3.py`, `gtp_materials_graph.py`), from DLCA's results,
    for a side-by-side look at thesis Figures 2-3 to 2-7.
""")

code(r'''
import json
from pathlib import Path

# The Study 1 input lives in the repository's tests/data/study1/.
# Look for it from the folder this notebook runs in, upwards.
here = Path.cwd().resolve()
DATA = next(
    p / "tests" / "data" / "study1"
    for p in [here, *here.parents]
    if (p / "tests" / "data" / "study1").is_dir()
)


def load(name):
    """The input file `name`.json as a plain dict."""
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
''')

md(r"""
## The input file

The CSV has one row per material: kg of CO₂, CH₄ and N₂O per kg of
material, and for the bio-based ones the carbon held (as kg CO₂)
and the rotation period. That fits the
[`BuildingInventory` schema](../../../docs/inputs.md) directly: each material
is 1 kg (`"unit": "kg"`) with its amounts in module `A1-A3`, a `biogenic`
block for the bio-based ones and a `carbonation` block for the concrete. The
thesis groups (structure, finishing, insulation) become the assemblies.

Writing the converter met these points:

!!! note "User note 0: which CH₄ key"
    DLCA has two CH₄ keys: `ch4` (non-fossil) and `ch4_fossil` (fossil,
    which is also oxidised to CO₂ in the air). `ch4_fossil` is optional.
    The thesis treated all CH₄ alike, with no oxidation (`fossil_CH4 =
    False`), so all of it goes under `ch4`, even though the CSV has a
    fossil column. Tutorial 1 and the example inventories put supply-chain
    CH₄ under `ch4_fossil`; doing so here would raise steel by about
    0.008 kg CO₂e/kg at year 100.

!!! note "User note 1: a building for one kilogram"
    A study of materials has to be written as a building: a `name`, a
    `study_period` and assemblies, with `schema_version` 2 or later for
    `biogenic` and 3 for `carbonation`. The study period means nothing for
    a cradle-to-gate study but is required; 60 years is used, as in the
    thesis.

!!! note "User note 2: whole numbers only"
    The rotation read from the CSV is a float (40.0). The schema is strict
    and refuses it ("Input should be a valid integer"); the converter
    writes `int(...)`.

!!! note "User note 3: annual crops"
    Straw and hemp are annual crops (rotation 1 year in the thesis, all
    uptake in year 1). DLCA's Gaussian regrowth needs a rotation of at least
    2 years ("Input should be greater than or equal to 2"). The other
    option, `"instant"`, puts all the uptake in the product's year, year 0:
    one year earlier than the thesis.

!!! note "User note 4: carbonation needs an end of life"
    `end_of_life` (a crushed stockpile, with the `radius` of the pieces in
    mm) is required, so carbonation cannot be entered for use only. Study 1
    stops at B1, so the stockpile (module `carbonation-eol`) is taken out
    below. A concrete in kg also needs `volume` (m³ per kg), which the
    error message asks for.

The file loads and validates like the tutorials' examples:
""")

code(r"""
from dlca.inventory import BuildingInventory

inventory = BuildingInventory.model_validate(load("study1_materials"))
PARAMETERS = "AR5"  # as the thesis
for assembly in inventory.assemblies:
    for m in assembly.materials:
        extra = []
        if m.biogenic:
            extra.append(f"biogenic {m.biogenic.co2} kg CO2, {m.biogenic.regrowth}"
                         + (f" {m.biogenic.rotation} yr" if m.biogenic.rotation else ""))
        if m.carbonation:
            extra.append(f"carbonation {m.carbonation.strength_class} MPa")
        print(f"{assembly.name:11s} {m.name:16s} {m.quantity} {m.unit}  " + "; ".join(extra))
""")

code(r"""
# The concrete, as written in the file
materials = [m for a in load("study1_materials")["assemblies"] for m in a["materials"]]
next(m for m in materials if m["name"] == "Concrete")
""")

md(r"""
## Build an emission series

As in tutorial 1, take one material from the file and put its A1–A3 amounts
in year 0. The thesis reads results up to year 500, so the series needs 501
values (years 0 to 500), not the 101 of the tutorial.
""")

code(r"""
YEARS = 501  # years 0..500
READ = [20, 100, 500]  # the thesis reading years

steel = load("study1_materials")["assemblies"][0]["materials"][0]
per_kg = steel["modules"]["A1-A3"]  # kg of each gas per kg
print(steel["name"], steel["quantity"], steel["unit"], per_kg)

emissions = {gas: [0.0] * YEARS for gas in per_kg}
for gas, amount in per_kg.items():
    emissions[gas][0] = amount * steel["quantity"]
""")

md(r"""
## Assess it

The thesis used the IPCC AR5 parameters, so every run here does too.
""")

code(r"""
from dlca import assess

result = assess(emissions, parameters=PARAMETERS, horizon=100)
result.parameter_set, result.horizon, len(result.gwi.dynamic)
""")

md(r"""
## Read the results

Tutorial 1 shows `gwi.dynamic` (kg CO₂e) and `temperature.total` (K). The
thesis also reports the integrated radiative forcing, in W·yr/m².

!!! note "User note 5: integrated forcing"
    The tutorials never show the radiative forcing. It took the
    [API reference](../../../docs/api/result.md) to find
    `forcing.total_integrated` (W·yr/m²) and `forcing.total` (W/m²).
""")

code(r'''
import pandas as pd


def read(result, years=READ):
    """The thesis quantities of one result, in the reading years."""
    return pd.DataFrame(
        {
            "GWI dynamic [kg CO2e]": result.gwi.dynamic[years],
            "GWI static [kg CO2e]": result.gwi.static[years],
            "Integrated forcing [W yr/m2]": result.forcing.total_integrated[years],
            "ΔT [K]": result.temperature.total[years],
        },
        index=pd.Index(years, name="year"),
    )


read(result)
''')

md(r"""
For one pulse in year 0 the dynamic GWI at year 100 equals the static
GWP-100 sum, as tutorial 1 says.

## The whole inventory

For the biogenic uptake and the carbonation, the whole file goes into
[`assess_building()`](../../../docs/api/inventory.md), as in tutorial 3.

!!! note "User note 6: the series length"
    `assess_building()` returns `study_period + horizon + 2` = 162 years by
    default: the `horizon` sets both the CO₂e normalisation and the length.
    Reading year 500 needs `years=501`, which the tutorials do not show; it
    is in the API reference.
""")

code(r"""
import warnings

from dlca import assess_building

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    building_result = assess_building(inventory, parameters=PARAMETERS, horizon=100, years=YEARS)
for w in caught:
    print("Warning:", str(w.message)[:300], "...")
print("series length:", building_result.years)
""")

md(r"""
The warning is the one tutorial 3 explains: regrowth uptake after year 100
counts as zero in the *sliding* series. Study 1 does not use them.

`by_material` has one row per material with GWI and GTP. In the layout of
thesis Table 2-4:
""")

code(r"""
def table(rows, year=100):
    t = pd.DataFrame(
        {
            f"GWI dynamic, year {year}": {k[1]: m.gwi_dynamic[year] for k, m in rows.items()},
            f"GWI static, year {year}": {k[1]: m.gwi_static[year] for k, m in rows.items()},
        }
    )
    t["% difference (1 - dynamic/static)"] = 100 * (1 - t.iloc[:, 0] / t.iloc[:, 1])
    return t.round(3)


table(building_result.by_material)
""")

md(r"""
## Concrete carbonation

[`timeline()`](../../../docs/api/inventory.md) places each module in its
years. The concrete's in-use uptake and its (required) stockpile:
""")

code(r"""
from dlca.inventory import CARBONATION_EOL_MODULE, timeline

t = timeline(inventory, horizon=100, years=YEARS)
for (_, mat, module), s in t.parts.items():
    if mat != "Concrete":
        continue
    years = s["co2"].nonzero()[0]
    when = ("no year (empty)" if len(years) == 0 else
            f"year {years[0]}" if len(years) == 1 else f"years {years[0]}-{years[-1]}")
    print(f"{module:20s} {s['co2'].sum():+.4f} kg CO2, {when}")
""")

md(r"""
The 74.7 mm cube is fully carbonated after 10 years (a 6 mm/√yr front from
four sides), so the stockpile has nothing left to take up. For a bigger
piece it would, and it would have to be removed for an A1–A3 + B1 scope.

## Each material over time

!!! note "User note 7: forcing and temperature per material"
    The `by_material` rows hold GWI and GTP only. The thesis plots the
    integrated forcing (W·yr/m²) and the temperature change (K) of each
    material. For those, and to drop a module, each material's parts of the
    `timeline()` go back into `assess()`. It works, but a user has to find
    `Timeline.parts` and its `(assembly, material, module)` keys.
""")

code(r'''
import numpy as np

GASES = ["co2", "ch4", "n2o"]  # the gases in the file (no ch4_fossil)
OUT_OF_SCOPE = {CARBONATION_EOL_MODULE}  # Study 1 stops at B1


def per_material(inventory, parameters=PARAMETERS):
    """Each material's yearly emissions (without the stockpile) and their assess()."""
    t = timeline(inventory, horizon=100, years=YEARS)
    series = {}
    for (_, mat, module), s in t.parts.items():
        if module in OUT_OF_SCOPE:
            continue
        acc = series.setdefault(mat, {g: np.zeros(t.years) for g in GASES})
        for g in GASES:
            acc[g] += s[g]
    return {m: assess(e, parameters=parameters, horizon=100) for m, e in series.items()}, series


results, series = per_material(inventory)
pd.concat({m: read(r) for m, r in results.items()}, names=["material"]).unstack("year")
''')

md(r"""
Steel here is the same as the single `assess()` run above:
""")

code(r"""
float(np.max(np.abs(results["Steel"].gwi.dynamic - result.gwi.dynamic)))
""")

md(r"""
### Figures 2-3 to 2-5

As in the thesis: each panel highlights one material, with all the others
in grey behind it; years 0 to 120, the thesis analysis period.
""")

code(r'''
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

# thesis order and tick labels
LABELS = {
    "Steel": "Steel", "Concrete": "Concrete", "Glulam": "GLT", "Bamboo": "Bamboo",
    "OSB": "OSB", "Mineral plaster": "Mineral \nPlaster", "Gypsum board": "Gypsum",
    "Ceramic tiles": "Ceramic \n Tiles", "Solid wood": "Solid Wood",
    "Clay plaster": "Clay \nPlaster", "Straw": "Straw", "Hemp fibres": "Hemp \nFibers",
}
DARK_SEAGREEN = LinearSegmentedColormap.from_list("dark:seagreen", ["#303030", "seagreen"])
LAST = 120  # thesis AnalysisPeriod(0, 120)


def small_multiples(values, ylabel):
    """One panel per material, as in agwp_multiple_graphs.py."""
    yrs = np.arange(LAST + 1)
    fig, axes = plt.subplots(4, 3, figsize=(9, 8), sharex=True, sharey=True)
    for i, (ax, m) in enumerate(zip(axes.flat, LABELS, strict=True)):
        for other in LABELS:
            ax.plot(yrs, values[other][: LAST + 1], color=".7", linewidth=1)
        ax.plot(yrs, values[m][: LAST + 1], color=DARK_SEAGREEN(i / (len(LABELS) - 1)),
                linewidth=2, zorder=5)
        ax.text(.65, .85, LABELS[m], transform=ax.transAxes, fontweight="bold")
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    for ax in axes[:, 0]:
        ax.set_ylabel(ylabel)
    fig.tight_layout()
    plt.show()
''')

code(r"""
# Figure 2-3: instantaneous radiative forcing
small_multiples({m: r.forcing.total for m, r in results.items()}, "$W/m^2$")
""")

code(r"""
# Figure 2-4: integrated radiative forcing
small_multiples({m: r.forcing.total_integrated for m, r in results.items()}, "$W-yr/m^2$")
""")

code(r"""
# Figure 2-5: global temperature change
small_multiples({m: r.temperature.total for m, r in results.items()}, "$\\Delta K$")
""")

md(r"""
## Contribution of each gas

`building_result.by_gas` splits the whole inventory by gas, not each
material. So each gas of each material goes into `assess()` on its own; the
parts add up to the material's total because the response is linear. The
table gives them at years 20, 100 and 500: the numbers behind thesis
Figure 2-7.
""")

code(r"""
rows = []
for m, e in series.items():
    for gas in GASES:
        r = assess({gas: e[gas]}, parameters=PARAMETERS, horizon=100)
        rows += [(m, y, gas, r.gwi.dynamic[y]) for y in READ]
by_gas = pd.DataFrame(rows, columns=["material", "year", "gas", "GWI"]).pivot_table(
    index=["year", "material"], columns="gas", values="GWI"
)[GASES]

by_gas.unstack("year").swaplevel(axis=1).sort_index(axis=1)[READ].loc[list(series)].round(4)
""")

md(r"""
### Figures 2-7 and 2-6

The thesis figures give the contributions in integrated forcing (W·yr/m²,
Figure 2-7) and temperature (K, Figure 2-6), with the biogenic uptake as its
own bar in Figure 2-7. Each `assess()` result already splits the forcing and
temperature by gas (`forcing.co2_integrated`, `temperature.ch4`, ...); the
uptake is the `biogenic-uptake` part of the `timeline()` (module
`UPTAKE_MODULE`), assessed on its own. The concrete's carbonation stays in
CO₂, as in the thesis.
""")

code(r'''
from dlca.inventory import UPTAKE_MODULE

uptake = {
    mat: assess({"co2": s["co2"]}, parameters=PARAMETERS, horizon=100)
    for (_, mat, module), s in timeline(inventory, horizon=100, years=YEARS).parts.items()
    if module == UPTAKE_MODULE
}
WIDTH = 0.25
# the y ranges of the thesis panels, so the bars compare by eye
THESIS_YLIM = {
    "GWI": {20: (-2e-13, 2e-13), 100: (-2e-13, 2.2e-13), 500: (-7e-13, 7.8e-13)},
    "AGTP": {20: (-2e-15, 2e-15), 100: (-2e-15, 2e-15), 500: (-2e-15, 2e-15)},
}


def thesis_axes(ax, year, what, ylabel):
    ax.set_xticks(np.arange(len(LABELS)) + WIDTH, list(LABELS.values()), fontsize=10, rotation=45)
    ax.set_title(f"Contribution of GHGs to {what} at Year {year}")
    ax.set_ylabel(ylabel)
    lo, hi = ax.get_ylim()
    t_lo, t_hi = THESIS_YLIM[what][year]
    ax.set_ylim(min(lo, t_lo), max(hi, t_hi))  # widen only if DLCA's bars do not fit


def gwi_bars(ax, year):
    """Figure 2-7 (one panel): CO2, CO2 uptake, CH4, N2O in W yr/m2."""
    for i, m in enumerate(LABELS):
        f = results[m].forcing
        up = uptake[m].forcing.co2_integrated[year] if m in uptake else 0.0
        ax.bar(i, f.co2_integrated[year] - up, WIDTH, color="lightskyblue", edgecolor="black")
        ax.bar(i, up, WIDTH, color="springgreen", edgecolor="black", linestyle="--")
        ax.bar(i + WIDTH, f.ch4_integrated[year], WIDTH, color="lemonchiffon", edgecolor="black")
        ax.bar(i + 2 * WIDTH, f.n2o_integrated[year], WIDTH, color="lightsalmon", edgecolor="black")
    ax.legend(["$CO_2$", "$CO_2$ Uptake", "$CH_4$", "$N_2O$"])
    thesis_axes(ax, year, "GWI", "$W-yr/m^2$")


def gtp_bars(ax, year):
    """Figure 2-6 (one panel): net CO2, CH4, N2O in K."""
    for i, m in enumerate(LABELS):
        T = results[m].temperature
        ax.bar(i, T.co2[year], WIDTH, color="lightskyblue", edgecolor="black")
        ax.bar(i + WIDTH, T.ch4[year], WIDTH, color="lemonchiffon", edgecolor="black")
        ax.bar(i + 2 * WIDTH, T.n2o[year], WIDTH, color="lightsalmon", edgecolor="black")
    ax.legend(["$CO_2$", "$CH_4$", "$N_{2}O$"])
    thesis_axes(ax, year, "AGTP", "$\\Delta K$")


for bars, name in [(gwi_bars, "Figure 2-7"), (gtp_bars, "Figure 2-6")]:
    fig, axes = plt.subplots(1, 3, figsize=(18, 6))
    for ax, year in zip(axes, READ, strict=True):
        bars(ax, year)
    fig.suptitle(name)
    fig.tight_layout()
    plt.show()
''')

md(r"""
The bars follow thesis Figures 2-7 and 2-6 panel by panel, with one
exception: solid wood's uptake at year 500 (about −5.5e-13 W·yr/m² here,
about −4.7e-13 in the printed Figure 2-7). The thesis code in the repository
gives a net CO₂ forcing of −5.22e-13 for solid wood at year 500, against
DLCA's −5.34e-13. So the printed bar does not come from that code (the
script that drew Figure 2-7 is not in the repository).

CO₂ (with the uptake) dominates every material. CH₄ weighs most at year 20
(steel: 0.146 of 0.758 kg CO₂e, about a fifth); its GWI hardly grows after
year 100, while CO₂'s keeps growing. N₂O shows mainly for straw, as the
thesis found.
""")

md(r"""
## Against the thesis

Thesis Table 2-4 (GWIdyn and GWIstatic at year 100, AR5), against the
per-material results above.
""")

code(r"""
TABLE_2_4 = {  # material: (GWIdyn,100, GWIstatic,100) in kg CO2e/kg, as printed
    "Steel": (2.43, 2.43), "Concrete": (0.16, 0.16), "Glulam": (-0.17, -0.47),
    "Bamboo": (-0.51, -0.55), "OSB": (-0.27, -0.57), "Mineral plaster": (0.67, 0.67),
    "Gypsum board": (0.33, 0.33), "Ceramic tiles": (0.48, 0.48), "Solid wood": (-1.15, -1.72),
    "Clay plaster": (0.03, 0.03), "Straw": (-1.35, -1.36), "Hemp fibres": (-1.39, -1.40),
}

pd.DataFrame(
    {
        m: {
            "thesis GWIdyn,100": TABLE_2_4[m][0],
            "DLCA GWIdyn,100": r.gwi.dynamic[100],
            "thesis GWIstatic,100": TABLE_2_4[m][1],
            "DLCA GWIstatic,100": r.gwi.static[100],
        }
        for m, r in results.items()
    }
).T.round(3)
""")

md(r"""
- **A1–A3 only** (steel, plasters, gypsum, tiles): the same.
- **Wood products and bamboo**: DLCA takes up all of the declared biogenic
  carbon; the thesis code takes up 97.9–99.3 % (it samples the regrowth
  curve at whole years instead of integrating it). Glulam and OSB are about
  0.04 kg CO₂e/kg more negative in DLCA.
- **Straw and hemp**: uptake in year 0 here, year 1 in the thesis (User
  note 3).
- **Concrete**: DLCA takes up about 0.045 kg CO₂/kg; the thesis run took up
  almost nothing, because of two errors in the thesis carbonation run (the
  cement content entered per kg instead of per m³, and a cube geometry that
  stops being valid once the carbonation fronts meet).

## What it was like to use

| # | What | Kind |
|---|---|---|
| 0 | Two CH₄ keys; the thesis's undivided CH₄ goes under `ch4`, unlike the examples | Docs |
| 1 | A material study must be written as a "building" with a study period | Design |
| 2 | `rotation` must be an `int`; 40.0 from a CSV is refused (clear message) | Friction |
| 3 | No Gaussian regrowth under 2 years; annual crops become `instant` (year 0) | Science choice |
| 4 | Carbonation requires an end-of-life stockpile; no use-only option | Design |
| 5 | Radiative forcing (`forcing.total_integrated`) is not in the tutorials | Docs |
| 6 | Reading at year 500 needs `years=`; `horizon` also sets the length | Docs |
| 7 | `by_material` has no forcing or ΔT; needs `timeline().parts` + `assess()` | API |
| 8 | No plotting function; the uptake bar needs one more `assess()` per material | API |

The thesis inventory fits the input schema directly, everything Study 1
needs could be done with the public API and AR5, and the validation messages pointed
to each fix. The work-arounds (notes 3, 4 and 7) are where a user without
the thesis behind them would most likely go wrong or give up.
""")

nb = {
    "cells": cells,
    "metadata": {
        "kernelspec": {
            "display_name": "Python 3 (ipykernel)",
            "language": "python",
            "name": "python3",
        },
        "language_info": {"name": "python"},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}
for i, c in enumerate(nb["cells"]):
    c["id"] = f"s1-{i:02d}"
out.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print("wrote", out, len(cells), "cells")
