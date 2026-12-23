"""Write ch4_structural_systems.ipynb (cells only, no outputs).

python make_notebook.py ch4_structural_systems.ipynb

Then run the repository's hooks on it, which format the code cells (ruff) and
normalise the JSON (nbstripout), as for the committed copy:

    uv run pre-commit run --files review/fk/ch4/ch4_structural_systems.ipynb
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
# Chapter 4: three structural systems, as a DLCA user

This notebook repeats Chapter 4 of Khajah (2023) with the DLCA package only.
Three functionally equivalent structural systems for the same 230,000 ft²
office building (mass timber, composite steel and post-tensioned concrete)
are assessed over A1–A3, A4, carbon uptake in use (B1) and end of life
(C2–C4), with the IPCC AR5 parameter set, as in the thesis. It follows the
thesis sections:

1. the traditional (static) LCA (thesis Figure 4-4);
2. biogenic carbon accounting for the timber system (Figure 4-5);
3. the dynamic LCA results (Figure 4-6);
4. carbonation of the concrete (Figures 4-7 to 4-9), against the thesis.

It follows the layout of [tutorial 3](../../../docs/tutorials/03_building.ipynb)
and, like the Study 1 notebook, is written as a user would work: from the
tutorials, the [inputs page](../../../docs/inputs.md) and the error messages.
Where that was not enough, a **User note** says what was missing; the last
section collects them.

!!! note "Thesis data, not illustrative"
    The inputs are [`tests/data/ch4/`](../../../tests/data/ch4/README.md)
    `timber.json`, `steel.json` and `concrete.json`, made from the thesis
    workbook `case_study_kgco2e_NRMCA.xlsx` by `xlsx_to_inventory.py`. Their
    README gives the mapping and hand totals.

!!! note "Plots"
    DLCA has no plotting function (the tutorials draw their own), so the
    plots here are drawn with matplotlib from DLCA's results, in the style
    of the thesis scripts (`compare_equivalence_apr2.py`, `compare_mar_30.py`,
    `compare_all_30.py`), to compare with thesis Figures 4-4 to 4-9.
""")

code(r'''
import json
from pathlib import Path

# The Chapter 4 inputs live in the repository's tests/data/ch4/.
# Look for them from the folder this notebook runs in, upwards.
here = Path.cwd().resolve()
DATA = next(
    p / "tests" / "data" / "ch4"
    for p in [here, *here.parents]
    if (p / "tests" / "data" / "ch4").is_dir()
)


def load(name):
    """The input file `name`.json as a plain dict."""
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
''')

md(r"""
## The input files

The thesis workbook gives, for each system, the mass and the A1–A3 CO₂ of
each material (EPD values entered as CO₂), the biogenic carbon of the wood,
and one line of A4 and end-of-life (Tally) emissions for the whole system.
The concrete mixes come with their NRMCA cement content and strength. Most of
this fits the [`BuildingInventory` schema](../../../docs/inputs.md) directly;
the README of `tests/data/ch4/` lists every choice. Writing the converter met
these points:

!!! note "User note 1: geometry is the user's job"
    The thesis carbonation model takes a geometry (each mix as a 0.6 m
    wall, two faces exposed). DLCA takes the exposed area per declared
    unit, so the user turns the wall into 2 / 0.6 = 3.33 m² per m³ by hand.
    It is simple once seen, but no tutorial shows it.

!!! note "User note 2: concrete in kg, carbonation in m³"
    The thesis gives concrete in kg. Carbonation works per m³ (or needs a
    `volume` per unit), so the quantity becomes kg / 2,400 m³: the user
    has to choose a density.

!!! note "User note 3: exposure and strength classes"
    The thesis uses exposure classes and CO₂ concentrations (XC I at
    800 ppm, XC II at 260 ppm for the foundation). DLCA has Lagerblad's
    five environments (`indoors`, `sheltered`, `exposed`, `wet`, `buried`)
    and four strength bands. XC I becomes `indoors`; the foundation is a
    judgement (`buried` here, `wet` is the alternative). Neither the
    tutorials nor the API reference say how the classes compare.

!!! note "User note 4: cement, fly ash and degree of carbonation"
    `cement` is the Portland part only, and fly ash gets no credit, where
    the thesis model credits the CSH that fly ash forms. DLCA's
    `degree_of_carbonation` defaults to 0.75; the thesis carbonated all the
    cement paste (φ = 1). The default is kept: this is DLCA's model.

!!! note "User note 5: emissions of the whole system"
    A4 and the Tally end of life are one line for the whole system, not
    per material. A `BuildingInventory` has no place for that: it is
    entered as a material of its own ("Transport and end of life
    (Tally)", 1 `item`), with the Tally C2–C4 under `C4`.
    (`BuildingTotals` takes whole-building amounts, but then there are no
    materials, biogenic carbon or carbonation.)
""")

code(r"""
from dlca.inventory import BuildingInventory

SYSTEMS = {
    "timber": "Mass timber",
    "steel": "Composite steel",
    "concrete": "Post-tensioned concrete",
}
for name in SYSTEMS:
    inventory = BuildingInventory.model_validate(load(name))
    print(inventory.name, "| study period", inventory.study_period, "yr")
    for assembly in inventory.assemblies:
        for m in assembly.materials:
            extra = []
            if m.biogenic:
                extra.append(f"biogenic {m.biogenic.regrowth} {m.biogenic.rotation} yr")
            if m.carbonation:
                extra.append(
                    f"carbonation {m.carbonation.strength_class}, "
                    f"{m.carbonation.surfaces[0].exposure}"
                )
            print(f"   {assembly.name:12s} {m.name:45s} {m.quantity:>14,.1f} {m.unit:4s} "
                  + "; ".join(extra))
""")

md(r"""
## The thesis runs

Each file is the thesis run with carbonation and a 40-year Gaussian
regrowth. The other runs of the chapter change one or two fields, so they
are made from the files, in the way tutorial 4 makes its scenarios:

- **no carbonation**: remove the `carbonation` fields;
- **−1/+1**: `regrowth` `"instant"` (all uptake in year 0). The "+1" is
  already in the Tally end of life, which includes the release of the
  wood's carbon;
- **75-year rotation**: `rotation` 75;
- **no replanting** (the thesis "worst case"): `regrowth` `"none"`.
""")

code(r'''
def variant(name, *, carbonation=True, regrowth="gaussian", rotation=40):
    """One system, as a validated BuildingInventory, with the thesis options."""
    data = load(name)
    for assembly in data["assemblies"]:
        for m in assembly["materials"]:
            if not carbonation:
                m.pop("carbonation", None)
            if "biogenic" in m:
                m["biogenic"] = {"co2": m["biogenic"]["co2"], "regrowth": regrowth}
                if regrowth == "gaussian":
                    m["biogenic"]["rotation"] = rotation
    return BuildingInventory.model_validate(data)


variant("timber", regrowth="instant").assemblies[0].materials[0].biogenic
''')

md(r"""
## Assess one system

`assess_building()` as in tutorial 3, with AR5. The thesis reads results up
to year 500.

!!! note "User note 6: the series length"
    By default the series is `study_period + horizon + 2` = 162 years long:
    the `horizon` sets both the CO₂e normalisation and the length. Year 500
    needs `years=501`, which the tutorials do not show.
""")

code(r'''
import warnings

from dlca import assess_building

PARAMETERS = "AR5"  # as the thesis
YEARS = 501  # years 0..500
READ = [20, 100, 500]  # the thesis reading years

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    timber = assess_building(variant("timber"), parameters=PARAMETERS, horizon=100, years=YEARS)
for w in caught:
    print("Warning:", str(w.message)[:300], "...")


def run(inventory):
    """assess_building() with the thesis settings; the sliding warning is expected."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return assess_building(inventory, parameters=PARAMETERS, horizon=100, years=YEARS)
''')

code(r"""
import matplotlib.pyplot as plt
import numpy as np

# The thesis colours (compare_equivalence_apr2.py and compare_all_30.py)
COLOURS = {
    "Mass timber": "tab:green", "Mass timber, no replanting": "tab:orange",
    "Mass timber, -1/+1": "tab:brown", "Mass timber, 75 yr": "tab:cyan",
    "Composite steel": "tab:blue", "Post-tensioned concrete": "tab:purple",
}
""")

md(r"""
The warning is the one tutorial 3 explains (uptake after year 100 counts as
zero in the *sliding* series, which the thesis does not use).

### By module

As in tutorial 3, one row per module, in kg CO₂e at year 100:
""")

code(r'''
import pandas as pd


def table(rows, year=100):
    """GWI dynamic and static of each row in one year, in kg CO2e."""
    return pd.DataFrame(
        {
            f"GWI dynamic, year {year}": {str(k): m.gwi_dynamic[year] for k, m in rows.items()},
            f"GWI static, year {year}": {str(k): m.gwi_static[year] for k, m in rows.items()},
        }
    ).round(0)


table(timber.by_module)
''')

md(r"""
`C4` holds the whole Tally end of life (C2–C4), in year 61: DLCA puts the end
of life in the year after the study period (decision record
[0014](../../../docs/decisions/0014-module-timing.md)); the thesis put it in
year 60.

## 1. Traditional LCA (thesis Figure 4-4)

The thesis compares, without carbonation, the timber system with −1/+1
biogenic accounting and without replanting, against steel and concrete. The
static GWI (`gwi.static`) is the running sum of each year's emissions times
GWP-100; with CO₂ only it is the cumulative CO₂.
""")

code(r"""
static_runs = {
    "Mass timber, -1/+1": run(variant("timber", carbonation=False, regrowth="instant")),
    "Mass timber, no replanting": run(variant("timber", carbonation=False, regrowth="none")),
    "Composite steel": run(variant("steel", carbonation=False)),
    "Post-tensioned concrete": run(variant("concrete", carbonation=False)),
}
pd.DataFrame(
    {
        name: {f"year {y}": r.total.gwi.static[y] / 1000 for y in READ}
        for name, r in static_runs.items()
    }
).T.round(0).rename_axis("GWI static [t CO2e]")
""")

md(r"""
Year 20 holds the year-0 emissions (and the −1 credit); year 100 adds the end
of life. Nothing changes after that. As thesis Figure 4-4:
""")

code(r"""
fig, ax = plt.subplots(figsize=(8, 6))
width = 0.2
for i, (name, r) in enumerate(static_runs.items()):
    x = np.arange(len(READ)) + (i - 1.5) * width
    ax.bar(x, [r.total.gwi.static[y] for y in READ], width=width,
           color=COLOURS[name],
           edgecolor="black", label=name)
ax.set_xticks(range(len(READ)), [f"Year {y}" for y in READ])
ax.set_ylabel("$kgCO_2e$")
ax.set_title("Traditional LCA (DLCA gwi.static, AR5)")
ax.legend(loc="upper left", fontsize="small")
fig.tight_layout()
""")

md(r"""
The bars match thesis Figure 4-4.

## 2. Biogenic carbon in the timber system (thesis Figure 4-5)

The thesis plots the cumulative carbon flux of the timber system for −1/+1
and for Gaussian regrowth with 40- and 75-year rotations.

!!! note "User note 7: cumulative carbon flux"
    No result holds the cumulative emissions. They are the running sum of
    the `timeline()` series (`Timeline.emissions()`), which the user adds
    up with `numpy.cumsum`.
""")

code(r"""
import numpy as np

from dlca.inventory import timeline

biogenic_runs = {
    "-1/+1": variant("timber", carbonation=False, regrowth="instant"),
    "Gaussian, 40 yr": variant("timber", carbonation=False, rotation=40),
    "Gaussian, 75 yr": variant("timber", carbonation=False, rotation=75),
}
picked = [0, 20, 40, 60, 61, 75, 100, 150, 500]
pd.DataFrame(
    {
        name: np.cumsum(timeline(inv, horizon=100, years=YEARS).emissions()["co2"])[picked] / 1000
        for name, inv in biogenic_runs.items()
    },
    index=pd.Index(picked, name="year"),
).round(0).rename_axis(columns="cumulative CO2 [t]")
""")

md(r"""
The three meet once the regrowth is complete. At year 61 the 75-year rotation
is the highest: the end-of-life pulse has come and part of the regrowth has
not. As thesis Figure 4-5 (`compare_mar_30.py`, years 0–200):
""")

code(r"""
fig, ax = plt.subplots(figsize=(6, 4.5))
for name, colour in [("Gaussian, 40 yr", "tab:green"), ("Gaussian, 75 yr", "tab:cyan"),
                     ("-1/+1", "tab:brown")]:
    t = timeline(biogenic_runs[name], horizon=100, years=YEARS)
    cumulative = np.cumsum(t.emissions()["co2"])
    ax.plot(cumulative[:201], color=colour, label=f"Timber - {name}")
ax.set_yticks(np.arange(0, 6e6, 1e6))
ax.set(xlabel="Years", ylabel="$kgCO_2e$", title="Emissions (cumulative, DLCA timeline)")
ax.legend(loc="lower right", prop={"size": 6})
fig.tight_layout()
""")

md(r"""
The thesis curves step up at year 60; here the end of life is in year 61. In
the thesis the 40-year curve ends a little above −1/+1 (its sampled Gaussian
takes up 97.9 % of the carbon); here the two end together.

The biogenic balance (tutorial 3) of the 40-year run:

!!! note "User note 8: stored carbon after a Tally end of life"
    The Tally end of life of the timber system includes the release of the
    wood's carbon, but its share is not known, so `released_co2` is 0 and
    the balance reports all of the carbon as still stored. With an
    aggregated end of life the "stored" figure is not meaningful.
""")

code(r"""
pd.DataFrame(
    {
        str(key): {
            "declared": b.declared,
            "uptake": b.uptake,
            "released as CO2": b.released_co2,
            "stored": b.stored,
        }
        for key, b in timber.biogenic.items()
    }
).round(0)
""")

md(r"""
## 3. Dynamic LCA results (thesis Figure 4-6)

Without carbonation, for the timber system (40-year rotation and no
replanting), steel and concrete: the instantaneous radiative forcing
(`forcing.total`, W/m²), its integral (`forcing.total_integrated`,
W·yr/m², the thesis "IRF"), the dynamic GWI (kg CO₂e) and the temperature
change (K).
""")

code(r"""
dynamic_runs = {
    "Mass timber": run(variant("timber", carbonation=False)),
    "Mass timber, no replanting": static_runs["Mass timber, no replanting"],
    "Composite steel": static_runs["Composite steel"],
    "Post-tensioned concrete": static_runs["Post-tensioned concrete"],
}


def read(result, years=READ):
    r = result.total
    return pd.DataFrame(
        {
            "Forcing [W/m2]": r.forcing.total[years],
            "IRF [W yr/m2]": r.forcing.total_integrated[years],
            "GWI dynamic [t CO2e]": r.gwi.dynamic[years] / 1000,
            "ΔT [K]": r.temperature.total[years],
        },
        index=pd.Index(years, name="year"),
    )


pd.concat({name: read(r) for name, r in dynamic_runs.items()}, names=["system"])
""")

md(r"""
As thesis Figure 4-6 (`compare_equivalence_apr2.py`, years 0–200): the
cumulative emissions, the instantaneous radiative forcing, the dynamic GWI
and the temperature change.
""")

code(r"""
dynamic_inventories = {
    "Mass timber": variant("timber", carbonation=False),
    "Mass timber, no replanting": variant("timber", carbonation=False, regrowth="none"),
    "Composite steel": variant("steel", carbonation=False),
    "Post-tensioned concrete": variant("concrete", carbonation=False),
}
span = slice(0, 201)
fig, axs = plt.subplots(4, 1, figsize=(10, 8))
for name, r in dynamic_runs.items():
    t = timeline(dynamic_inventories[name], horizon=100, years=YEARS)
    cumulative = np.cumsum(t.emissions()["co2"])
    colour = COLOURS[name]
    axs[0].plot(cumulative[span], color=colour)
    axs[1].plot(r.total.forcing.total[span], color=colour)
    axs[2].plot(r.total.gwi.dynamic[span], color=colour)
    axs[3].plot(r.total.temperature.total[span], color=colour, label=name)
for ax, title, unit in zip(
    axs,
    ["Emissions", "Instantaneous Radiative Forcing", "GWI (DLCA)", "Temperature change"],
    ["$kgCO_2e$", "$W/m^{2}$", "$kgCO_2e$", "$\\Delta K$"],
    strict=True,
):
    ax.set(title=title, ylabel=unit, xlabel="Years")
axs[3].legend(loc="lower right", prop={"size": 6})
fig.tight_layout()
""")

md(r"""
## 4. Carbonation (thesis Figures 4-7 to 4-9)

Each system with and without carbonation (Gaussian regrowth, 40 years). The
thesis reads the IRF at years 20, 100 and 500 and the share by which
carbonation lowers it. The IRF is shown in units of 10⁻⁷ W·yr/m².
""")

code(r"""
carb_runs = {
    (name, carb): run(variant(name, carbonation=carb))
    for name in SYSTEMS
    for carb in (False, True)
}
# The thesis figures also show the timber system without replanting.
for carb in (False, True):
    carb_runs[("timber, no replanting", carb)] = run(
        variant("timber", carbonation=carb, regrowth="none")
    )

rows = {}
for name in SYSTEMS:
    without, with_ = carb_runs[(name, False)].total, carb_runs[(name, True)].total
    row = {}
    for y in READ:
        a, b = without.forcing.total_integrated[y], with_.forcing.total_integrated[y]
        row[(f"year {y}", "IRF without")] = a * 1e7
        row[(f"year {y}", "IRF with")] = b * 1e7
        row[(f"year {y}", "lower by %")] = 100 * (a - b) / a
    rows[SYSTEMS[name]] = row
irf = pd.DataFrame(rows).T
irf.round(3)
""")

md(r"""
As thesis Figures 4-7, 4-8 and 4-9 (`compare_all_30.py`): plain bars without
carbonation, dotted bars with it, and the reduction in per cent.
""")

code(r"""
import matplotlib.patches as mpatches

BARS = [
    ("timber", "Mass timber", "Mass Timber"),
    ("timber, no replanting", "Mass timber, no replanting", "Mass Timber \n (No Replanting)"),
    ("steel", "Composite steel", "Steel"),
    ("concrete", "Post-tensioned concrete", "Concrete"),
]


def carbonation_bars(year):
    fig, ax = plt.subplots(figsize=(6.4, 4.8))
    width = 0.35
    for i, (key, name, _) in enumerate(BARS):
        without = carb_runs[(key, False)].total.forcing.total_integrated[year]
        with_ = carb_runs[(key, True)].total.forcing.total_integrated[year]
        ax.bar(i - width / 2, without, width=width, color=COLOURS[name], edgecolor="black")
        ax.bar(i + width / 2 + 0.02, with_, width=width, color=COLOURS[name], edgecolor="black",
               hatch="....")
        ax.text(i + width / 4, with_, "%.1f%%\n" % (100 * (without - with_) / without),
                fontsize="x-small")
    ax.set_xticks(range(len(BARS)), [label for _, _, label in BARS])
    ax.set_yticks(np.arange(0, 8e-7 if year < 500 else 2.6e-6, 1e-7 if year < 500 else 5e-7))
    ax.set_ylabel("$W-yr/m^2$")
    ax.set_title(f"IRF at year {year} (DLCA, AR5)")
    ax.legend(
        handles=[
            mpatches.Patch(facecolor="white", edgecolor="black", label="No Carbonation"),
            mpatches.Patch(facecolor=(1, 0, 0, 0.5), hatch="....", label="Carbonation"),
        ],
        loc="upper left",
    )
    fig.tight_layout()


for year in READ:
    carbonation_bars(year)
""")

md(r"""
In thesis Figure 4-8 (`carb100.png`) the legend labels are swapped: the dotted
bars are the runs with carbonation, as here.

The uptake itself, from the two carbonation modules of `timeline()` (tutorial
3), against the A1–A3 of the concrete mixes:
""")

code(r"""
from dlca.inventory import CARBONATION_EOL_MODULE, CARBONATION_UPTAKE_MODULE

rows = {}
for name in SYSTEMS:
    inv = variant(name)
    parts = timeline(inv, horizon=100, years=YEARS).parts
    concrete_a1a3 = sum(
        s["co2"].sum()
        for (_, m, mod), s in parts.items()
        if mod == "A1-A3" and m.startswith("Concrete ")
    )
    in_use = -sum(
        s["co2"].sum() for (_, _, mod), s in parts.items() if mod == CARBONATION_UPTAKE_MODULE
    )
    eol = -sum(s["co2"].sum() for (a, m, mod), s in parts.items() if mod == CARBONATION_EOL_MODULE)
    rows[SYSTEMS[name]] = {
        "concrete A1-A3 [t]": concrete_a1a3 / 1000,
        "uptake in use, years 1-60 [t]": in_use / 1000,
        "uptake at end of life, year 61 [t]": eol / 1000,
        "uptake / concrete A1-A3 [%]": 100 * (in_use + eol) / concrete_a1a3,
    }
pd.DataFrame(rows).T.round(1)
""")

md(r"""
### Against the thesis

The thesis does not print the values behind Figures 4-7 to 4-9; the ones
below come from running the thesis code (IRF in 10⁻⁷ W·yr/m²). Its text reports a reduction of up to
2 % at year 20 and up to 5.8 % at year 100.

The thesis code as it stands spreads the end-of-life value over years 60–74;
the figures in the thesis match a version that puts it in year 60 only, which
is the one used here.
""")

code(r"""
THESIS_IRF = {  # W yr/m2, without -> with carbonation, from the thesis code
    "Mass timber": {20: (1.19176e-07, 1.17491e-07), 100: (3.91782e-07, 3.69228e-07),
                    500: (1.52654e-06, 1.41113e-06)},
    "Composite steel": {20: (1.43308e-07, 1.42027e-07), 100: (5.45927e-07, 5.25784e-07),
                        500: (1.97418e-06, 1.86635e-06)},
    "Post-tensioned concrete": {20: (1.35204e-07, 1.33222e-07), 100: (5.17983e-07, 4.91409e-07),
                                500: (1.88187e-06, 1.74581e-06)},
}
pd.DataFrame(
    {
        system: {
            (f"year {y}", "thesis IRF without"): THESIS_IRF[system][y][0] * 1e7,
            (f"year {y}", "DLCA IRF without"): irf.loc[system, (f"year {y}", "IRF without")],
            (f"year {y}", "thesis lower by %"): 100
            * (1 - THESIS_IRF[system][y][1] / THESIS_IRF[system][y][0]),
            (f"year {y}", "DLCA lower by %"): irf.loc[system, (f"year {y}", "lower by %")],
        }
        for system in THESIS_IRF
    }
).T.round(3)
""")

md(r"""
- **Without carbonation** the two agree to within 1.5 %. The differences
  come from the Gaussian regrowth (DLCA integrates the curve and takes up all
  of the carbon, the thesis samples it: −1.5 % for timber) and from the end
  of life in year 61 instead of 60.
- **The carbonation benefit is about half the thesis's** (3.2 / 2.0 / 2.6 %
  at year 100 against 5.8 / 3.7 / 5.1 %). The models differ (Lagerblad
  against the thesis CH + CSH model): DLCA takes 0.75 of the cement's CaO,
  gives fly ash no credit, and has its own k values. The gap is largest at
  end of life and for the fly-ash mixes.

## What it was like to use

| # | What | Kind |
|---|---|---|
| 1 | The element geometry has to be reduced to an exposed area per declared unit by hand | Docs |
| 2 | Concrete in kg needs a density to go to m³ (or a `volume` per unit) | Friction |
| 3 | No guide from exposure classes (XC, CO₂ ppm) to Lagerblad's environments | Docs / science |
| 4 | `cement` is Portland only; no fly-ash credit; `degree_of_carbonation` 0.75 | Science choice |
| 5 | No place for whole-system emissions in a `BuildingInventory`; needs a stand-in | Design |
| 6 | Reading at year 500 needs `years=`; `horizon` also sets the length | Docs |
| 7 | No cumulative-emissions result; the user sums `timeline().emissions()` | API |
| 8 | With an aggregated end of life, the biogenic "stored" figure is not meaningful | Docs |

Everything Chapter 4 needs could be done with the public API and AR5: every
thesis run is a small edit of one input file, which made the variants easy.
The harder parts are the carbonation inputs (notes 1–4), where a user without
the thesis behind them would have to make the same judgements with no
guidance from the package.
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
    c["id"] = f"c4-{i:02d}"
out.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print("wrote", out, len(cells), "cells")
