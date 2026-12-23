"""Export the thesis (Khajah 2023, Chapter 2, "Study 1") material results to CSV.

Repeats the loop of DLCA_package/materials/compare_cf.py in the legacy thesis
code, unchanged: 1 kg of each of the 12 materials in
material_ghg_inventory_2_2.csv, modules A1-A3 (year 0) and B1 (carbonation of
concrete, years 1-60), Cherubini regrowth for the bio-based materials,
AnalysisPeriod(0, 500), TH = 100, AR5 parameters.

Run with the thesis environment (old pandas / numpy), not the DLCA one:

    ~/venvs/DLCA/bin/python -W ignore export_study1.py /path/to/DLCA-Transparency-main OUTDIR

Writes OUTDIR/thesis_study1.csv (one row per material and year) and
OUTDIR/thesis_study1_carbonation.csv (the concrete B1 pulses).
"""

import sys
from pathlib import Path

import pandas as pd

thesis_root = Path(sys.argv[1]).resolve()
outdir = Path(sys.argv[2]).resolve()
outdir.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(thesis_root))

from DLCA_package import DLCA  # noqa: E402
from DLCA_package.Carbonation import (  # noqa: E402
    XC,
    CarbonationEngine,
    CementType,
    ConcreteComponents,
    EnvironmentalInputs,
    Faces,
    Geometry,
    SCMType,
    ServiceLife,
    Shape,
    StructureEngine,
    Units,
)

TH = 100
CSV = thesis_root / "DLCA_package" / "materials" / "material_ghg_inventory_2_2.csv"

# Carbonation of 1 kg of 25 MPa concrete, exactly as compare_cf.conc_carbonation().
conc_service_life = ServiceLife(1, 60)
cement_kg = 282 / 2400
conc_mix = ConcreteComponents(Units.SI, SCMType.NONE, "25MPa", 25, CementType.I, cement_kg)
conc_geometry = Geometry(
    Shape.REC, 0.0746900791, 0.07469007910, 0.0746900791, faces_exposed=Faces.ALL
)
conc_env = EnvironmentalInputs(exposure_class=XC.I, carb_atm_conc=800)
conc_structure = StructureEngine.create_structure(conc_geometry)
my_inputs = StructureEngine.model_inputs(conc_service_life, conc_mix, conc_structure, conc_env)
conc_carb = CarbonationEngine.calc_carbonation(my_inputs)
# Diagnostic only (not used in the thesis results): the same cube with the
# cement content in kg per m3 (282), as the field expects, instead of 282/2400.
mix_282 = ConcreteComponents(Units.SI, SCMType.NONE, "25MPa", 25, CementType.I, 282)
carb_282 = CarbonationEngine.calc_carbonation(
    StructureEngine.model_inputs(conc_service_life, mix_282, conc_structure, conc_env)
)
pd.DataFrame(
    {
        "year": range(1, 61),
        "depth_m": list(conc_carb.results["x"]),
        "carbonated_volume_m3": list(conc_carb.results["Vc"]),
        "cumulative_uptake_as_run": list(conc_carb.results["Cs"]),
        "pulse_as_run": list(conc_carb.results["pulses"]),
        "cumulative_uptake_cement_282": list(carb_282.results["Cs"]),
        "pulse_cement_282": list(carb_282.results["pulses"]),
    }
).to_csv(outdir / "thesis_study1_carbonation.csv", index=False, float_format="%.17g")

emissions = pd.read_csv(CSV, index_col=False)
frames = []
for i in range(len(emissions)):
    name = emissions["Name"][i]
    b = conc_carb.results["pulses"] if "carb" in name else 0
    inv = dict(
        CO2=DLCA.EmissionsInventoryGHGi(
            material=DLCA.MaterialTypes.TEST,
            ghg=DLCA.GHGTypes.CO2,
            emissions_A=emissions["kgCO2"][i],
            emissions_B=b,
            emissions_C=0,
        ),
        CH4=DLCA.EmissionsInventoryGHGi(
            material=DLCA.MaterialTypes.TEST,
            ghg=DLCA.GHGTypes.CH4,
            emissions_A=emissions["kgCH4"][i],
            emissions_B=0,
            emissions_C=0,
        ),
        N2O=DLCA.EmissionsInventoryGHGi(
            material=DLCA.MaterialTypes.TEST,
            ghg=DLCA.GHGTypes.N2O,
            emissions_A=emissions["kgN2O"][i],
            emissions_B=0,
            emissions_C=0,
        ),
    )
    if "bio" in name:
        inv["CO2bio"] = DLCA.EmissionInventoryBio(
            material=DLCA.MaterialTypes.CLT,
            CO2_bio=emissions["kg CO2e/kg"][i],
            rot_period=emissions["Rotation Period"][i],
        )
    flux = DLCA.EmissionsFluxEngine.create_flux_mat(
        material=DLCA.MaterialTypes.TEST,
        time=DLCA.AnalysisPeriod(0, 500),
        timing=DLCA.MatEmissionsTiming(bldg_lifespan=60),
        emissions_inv=DLCA.EmissionsInventoryAllGHG(**inv),
    )
    engine = DLCA.DLCAEngine()
    engine.calc_decay(input_flux=flux)
    agwp = engine.calc_AGWP(time_horizon=TH)
    agtp = engine.calc_AGTP(time_horizon=TH)
    f = flux.flux_df
    df = pd.DataFrame(
        {
            "material": name,
            "year": f["time"].to_numpy(),
            "co2": f["CO2_flux"].to_numpy(dtype=float),
            "ch4": f["CH4_flux"].to_numpy(dtype=float),
            "n2o": f["N2O_flux"].to_numpy(dtype=float),
            "co2_irf": agwp.irf_df["CO2_IRF"].to_numpy(dtype=float),
            "ch4_irf": agwp.irf_df["CH4_IRF"].to_numpy(dtype=float),
            "n2o_irf": agwp.irf_df["N2O_IRF"].to_numpy(dtype=float),
            "irf_all": agwp.irf_df["IRF_all"].to_numpy(dtype=float),
            "lca_dyn": agwp.equiv_df["LCA_dyn"].to_numpy(dtype=float),
            "lca_static": agwp.equiv_df["LCA_static"].to_numpy(dtype=float),
            "co2_temp": agtp.temp_change_df["CO2_temp"].to_numpy(dtype=float),
            "ch4_temp": agtp.temp_change_df["CH4_temp"].to_numpy(dtype=float),
            "n2o_temp": agtp.temp_change_df["N2O_temp"].to_numpy(dtype=float),
            "temp_change": agtp.temp_change_df["temp_change"].to_numpy(dtype=float),
        }
    )
    frames.append(df)
    print(
        f"{name:36s} GWIdyn[100]={df.lca_dyn[TH]:.4f}  static[100]={df.lca_static[TH]:.4f}",
        flush=True,
    )

out = pd.concat(frames, ignore_index=True)
out.to_csv(outdir / "thesis_study1.csv", index=False, float_format="%.17g")
print("wrote", outdir / "thesis_study1.csv", len(out), "rows")
