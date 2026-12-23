"""Export the thesis (Khajah 2023, Chapter 4) structural-system results to CSV.

Runs the legacy thesis code (DLCA-Transparency repo) unchanged and records, for
every material of every scenario:

- the yearly emissions series the thesis built (`create_flux_mat` output), and
- the thesis results: CO2 instantaneous forcing, IRF (W yr m-2), LCA_dyn and
  LCA_static (kg CO2e), and temperature change (K).

Run with the thesis environment (old pandas / numpy), not the DLCA one:

    ~/venvs/DLCA/bin/python export_thesis.py /path/to/DLCA-Transparency-main OUTDIR

The output is read by compare_engine.py, which runs in the DLCA environment.
"""

import sys
from pathlib import Path

import pandas as pd

thesis_root = Path(sys.argv[1]).resolve()
outdir = Path(sys.argv[2]).resolve()
outdir.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(thesis_root))
sys.path.insert(0, str(thesis_root / "DLCA_package" / "case_study"))

import mat_func  # noqa: E402
from DLCA_package import DLCA  # noqa: E402

# Record every flux the thesis builds, without changing the thesis code.
_captured = []
_orig_create_flux_mat = DLCA.EmissionsFluxEngine.create_flux_mat


def _recording_create_flux_mat(*args, **kwargs):
    flux = _orig_create_flux_mat(*args, **kwargs)
    _captured.append(flux)
    return flux


DLCA.EmissionsFluxEngine.create_flux_mat = staticmethod(_recording_create_flux_mat)
mat_func.DLCA.EmissionsFluxEngine.create_flux_mat = staticmethod(_recording_create_flux_mat)

TH = 100

# THESIS_TIMING=single swaps in the commented-out "edit" version of
# MatEmissionsTiming found in DLCA.py (C in year 60 only, C_time = int(60)),
# instead of the active version (C assigned to each of years 60..74).
import os  # noqa: E402

TIMING = os.environ.get("THESIS_TIMING", "active")
if TIMING == "single":
    import numpy as np  # noqa: E402

    def _single_post_init(self):
        self.A_time = 0
        self.B_time = np.arange(1, self.bldg_lifespan + 1)
        self.C_time = int(self.bldg_lifespan)

    DLCA.MatEmissionsTiming.__post_init__ = _single_post_init
elif TIMING != "active":
    raise SystemExit(f"unknown THESIS_TIMING {TIMING!r}")

# (label, function, args) per material, exactly as in the thesis scripts:
# timber_system.py, steel_system.py, concrete_system.py (carbonation) and
# timber_no_carb.py, steel_no_carb.py, concrete_no_carb.py.
M, B, C, S, OTHER = (
    mat_func.system_mat,
    mat_func.system_bio,
    mat_func.system_conc,
    mat_func.system_sub_conc,
    mat_func.system_other_emissions,
)

SCENARIOS = {
    "timber_carb": (
        "timber_ei",
        [
            ("Glulam", B, (0,)),
            ("Steel", M, (1,)),
            ("Plywood", B, (2,)),
            ("5000-00", C, (3, 0)),
            ("6000-00", C, (4, 1)),
            ("5000-30-FA", S, (5, 2)),
            ("6000-30-FA", C, (6, 3)),
            ("CMU", M, (7,)),
            ("Mortar", M, (8,)),
            ("Other", OTHER, ()),
        ],
    ),
    "timber_nocarb": (
        "timber_ei",
        [
            ("Glulam", B, (0,)),
            ("Steel", M, (1,)),
            ("Plywood", B, (2,)),
            ("5000-00", M, (3,)),
            ("6000-00", M, (4,)),
            ("5000-30-FA", M, (5,)),
            ("6000-30-FA", M, (6,)),
            ("CMU", M, (7,)),
            ("Mortar", M, (8,)),
            ("Other", OTHER, ()),
        ],
    ),
    "steel_carb": (
        "steel_ei",
        [
            ("Steel", M, (1,)),
            ("Plywood", B, (2,)),
            ("5000-00", C, (3, 0)),
            ("6000-00", C, (4, 1)),
            ("5000-30-FA", S, (5, 2)),
            ("6000-30-FA_sub", S, (6, 3)),
            ("6000-30-FA", C, (7, 3)),
            ("CMU", M, (8,)),
            ("Mortar", M, (9,)),
            ("Other", OTHER, ()),
        ],
    ),
    "steel_nocarb": (
        "steel_ei",
        [
            ("Steel", M, (1,)),
            ("Plywood", B, (2,)),
            ("5000-00", M, (3,)),
            ("6000-00", M, (4,)),
            ("5000-30-FA", M, (5,)),
            ("6000-30-FA_sub", M, (6,)),
            ("6000-30-FA", M, (7,)),
            ("CMU", M, (8,)),
            ("Mortar", M, (9,)),
            ("Other", OTHER, ()),
        ],
    ),
    "concrete_carb": (
        "concrete_ei",
        [
            ("Steel", M, (1,)),
            ("Plywood", B, (2,)),
            ("5000-00", C, (3, 0)),
            ("6000-00", C, (4, 1)),
            ("5000-30-FA", S, (5, 2)),
            ("6000-30-FA", C, (6, 3)),
            ("CMU", M, (7,)),
            ("Mortar", M, (8,)),
            ("Other", OTHER, ()),
        ],
    ),
    "concrete_nocarb": (
        "concrete_ei",
        [
            ("Steel", M, (1,)),
            ("Plywood", B, (2,)),
            ("5000-00", M, (3,)),
            ("6000-00", M, (4,)),
            ("5000-30-FA", M, (5,)),
            ("6000-30-FA", M, (6,)),
            ("CMU", M, (7,)),
            ("Mortar", M, (8,)),
            ("Other", OTHER, ()),
        ],
    ),
}

only = set(sys.argv[3:])
frames = []
for scenario, (sheet, materials) in SCENARIOS.items():
    if only and scenario not in only:
        continue
    for label, func, args in materials:
        _captured.clear()
        if func is OTHER:
            agwp, agtp = func(sheet, TH)
        else:
            agwp, agtp = func(sheet, *args, TH)
        assert len(_captured) == 1, (scenario, label, len(_captured))
        flux = _captured[0].flux_df
        df = pd.DataFrame(
            {
                "scenario": scenario,
                "material": label,
                "year": flux["time"].to_numpy(),
                "co2": flux["CO2_flux"].to_numpy(dtype=float),
                "ch4": flux["CH4_flux"].to_numpy(dtype=float),
                "n2o": flux["N2O_flux"].to_numpy(dtype=float),
                "co2_radfor": agwp.irf_df["CO2_radfor"].to_numpy(dtype=float),
                "irf_all": agwp.irf_df["IRF_all"].to_numpy(dtype=float),
                "lca_dyn": agwp.equiv_df["LCA_dyn"].to_numpy(dtype=float),
                "lca_static": agwp.equiv_df["LCA_static"].to_numpy(dtype=float),
                "temp_change": agtp.temp_change_df["temp_change"].to_numpy(dtype=float),
            }
        )
        frames.append(df)
        print(f"{scenario:16s} {label:15s} GWIdyn[100]={df.lca_dyn[100]:.6g}", flush=True)

out = pd.concat(frames, ignore_index=True)
name = "thesis_ch4.csv" if TIMING == "active" else f"thesis_ch4_{TIMING}.csv"
out.to_csv(outdir / name, index=False, float_format="%.17g")
print("wrote", outdir / name, len(out), "rows")
