"""Step 1, engine check: thesis emission series through dlca.assess().

Reads the CSV written by export_thesis.py (thesis environment), feeds each
material's yearly series, exactly as the thesis built it, into
dlca.assess(parameters="AR5", horizon=100), and compares year by year with the
thesis outputs. Inventory, timing, biogenic and carbonation choices are held
fixed, so any difference here comes from the climate engine alone.

    uv run python review/fk/validation/compare_engine.py \
        review/fk/validation/data/thesis_ch4_single.csv

Thesis column -> DLCA field
    co2_radfor  -> forcing.co2                      W m-2 (start of year, after the pulse)
    irf_all     -> forcing.total_integrated         W yr m-2
    lca_dyn     -> gwi.dynamic                      kg CO2e
    lca_static  -> gwi.static                       kg CO2e
    temp_change -> temperature.total                K
"""

import sys

import numpy as np
import pandas as pd

import dlca

PAIRS = {
    "co2_radfor": lambda r: r.forcing.co2,
    "irf_all": lambda r: r.forcing.total_integrated,
    "lca_dyn": lambda r: r.gwi.dynamic,
    "lca_static": lambda r: r.gwi.static,
    "temp_change": lambda r: r.temperature.total,
}

path = sys.argv[1]
d = pd.read_csv(path)

rows = []
system = {}
for (scenario, material), g in d.groupby(["scenario", "material"], sort=False):
    g = g.sort_values("year")
    emissions = {"co2": g.co2.to_numpy(), "ch4": g.ch4.to_numpy(), "n2o": g.n2o.to_numpy()}
    r = dlca.assess(emissions, parameters="AR5", horizon=100)
    for col, get in PAIRS.items():
        thesis = g[col].to_numpy()
        new = np.asarray(get(r), dtype=float)
        scale = np.max(np.abs(thesis)) or 1.0
        rows.append(
            {
                "scenario": scenario,
                "material": material,
                "quantity": col,
                "max_abs_diff": np.max(np.abs(new - thesis)),
                "max_rel_to_peak": np.max(np.abs(new - thesis)) / scale,
                "thesis_y100": thesis[100],
                "dlca_y100": new[100],
            }
        )
        acc = system.setdefault((scenario, col), [0.0, 0.0])
        acc[0] = acc[0] + thesis
        acc[1] = acc[1] + new

res = pd.DataFrame(rows)
pd.set_option("display.width", 200)
print("Worst material-level difference per quantity (relative to that series' peak):")
print(res.groupby("quantity").max_rel_to_peak.max().to_string())
print()
print("System totals at years 20 / 100 / 500 (thesis vs DLCA):")
for (scenario, col), (t, n) in system.items():
    if col not in ("irf_all", "lca_dyn", "lca_static", "temp_change"):
        continue
    cells = "  ".join(
        f"y{y}: {t[y]:.6e} vs {n[y]:.6e} ({(n[y] - t[y]) / abs(t[y]):+.1e})" for y in (20, 100, 500)
    )
    print(f"{scenario:16s} {col:12s} {cells}")
res.to_csv(path.replace(".csv", "_engine_check.csv"), index=False)
