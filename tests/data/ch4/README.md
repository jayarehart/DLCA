# Thesis Chapter 4 inventories (real data)

The three structural systems of Khajah (2023), *master's thesis*, Chapter 4,
for the same 230,000 ft² five-storey office building: mass timber, composite
steel and post-tensioned concrete. Each is a DLCA `BuildingInventory`
(schema version 3). They were added on the review branch `review-fk` for the
internal review (record 0024) and are run by
`review/fk/ch4/ch4_structural_systems.ipynb`.

**Unlike `tests/data/inventories/`, these numbers are not illustrative.**
They come from the thesis workbook `case_study_kgco2e_NRMCA.xlsx`
(DLCA-Transparency repository, `DLCA_package/case_study/`): material
quantities from the design team, A1–A3 from EPDs (thesis Table 4-1; steel
rod and mortar from Ecoinvent), A4 and end of life from Tally, and the
concrete mixes from the NRMCA EPD. No test loads this folder; the
example-inventory tests are unchanged.

The files are made by `review/fk/ch4/xlsx_to_inventory.py` and validated
with `BuildingInventory` before they are written.

| File | Schema | What it is |
|---|---|---|
| `timber.json` | `BuildingInventory` | Mass timber system (sheet `timber_ei`) |
| `steel.json` | `BuildingInventory` | Composite steel system (sheet `steel_ei`) |
| `concrete.json` | `BuildingInventory` | Post-tensioned concrete system (sheet `concrete_ei`) |

Each file is the thesis run **with carbonation and Gaussian regrowth
(40 years)**. The other thesis runs differ in one or two fields and are
made from these files in the notebook: no carbonation (remove the
`carbonation` fields), −1/+1 (`regrowth` `instant`), a 75-year rotation
(`rotation` 75) and no replanting (`regrowth` `none`).

## Mapping from the thesis workbook

| Thesis | DLCA input |
|---|---|
| Service life 60 yr; end of life in year 60 | `study_period` 60; DLCA puts C1–C4 and the stockpile in year 61 (record 0014) |
| `kg`, `kgCO2` per material row (EPD GWI entered as CO₂; CH₄ and N₂O are 0) | `modules.A1-A3.co2` per declared unit |
| Steel, CMU, mortar, glulam, plywood | `unit` `kg`, `quantity` = kg |
| Concrete mixes | `unit` `m3`, `quantity` = kg / 2,400 (the thesis wall density) |
| Wood, steel, concrete groups (thesis Figure 4-2) | Assemblies `Wood`, `Steel`, `Concrete` |
| `kgBio` 1.8318 kg CO₂/kg, `Rotation Period` 40, Cherubini regrowth | `biogenic` `co2` 1.8318, `gaussian`, `rotation` 40 |
| "Other emissions": A4 (year 0) and Tally end of life C2–C4 for the whole system (row 9, columns `A4` and `EOL`) | Assembly `Whole system`, material "Transport and end of life (Tally)", 1 `item`: `A4` and `C4` (C2–C4 are timed alike in DLCA, so only the label differs). The Tally end of life of the timber system includes the release of biogenic carbon; its share is not known, so `released_co2` is left at 0 |
| Each mix idealised as a wall 0.6 m thick, two long faces exposed (`LENGTH_ONLY`) | One surface of 2 / 0.6 = 3.3333 m² per m³ |
| Compressive strength 34.5 MPa (5000 psi), 41.4 MPa (6000 psi) | `strength_class` `25-35`, `>35` |
| NRMCA `Cement` (kg/m³, Portland part; fly ash separate) | `cement` |
| Superstructure: XC I, 800 ppm | `exposure` `indoors`, `cover` `none` |
| Foundation (`system_sub_conc`): XC II, 260 ppm | `exposure` `buried` (a judgement; `wet` is the alternative) |
| End-of-life scenario 1 (code numbering): crushed to 10 cm spheres, first year only | `end_of_life` `radius` 50 mm, `years` 1 |
| φ_c = 1 (all cement paste carbonates); CO₂ concentration; credit for fly ash (CSH) | No equivalent: DLCA's `degree_of_carbonation` stays at its default 0.75, the CO₂ concentration is built into Lagerblad's k, and SCMs get no credit |
| CMU and mortar not carbonated | No `carbonation` field |

## Concrete mixes (per m³)

| Mix | A1–A3 co2 | Cement | Strength | k indoors / buried | a = uptake per m³ carbonated |
|---|---|---|---|---|---|
| 5000 psi, 0% SCM | 523.68 | 435.008 | 25–35 | 6.0 / 1.0 | 166.433 |
| 6000 psi, 0% SCM | 551.50 | 459.364 | >35 | 3.5 / 0.75 | 175.751 |
| 5000 psi, 30% fly ash | 406.04 | 329.088 | 25–35 | 6.0 / 1.0 | 125.908 |
| 6000 psi, 30% fly ash | 427.20 | 347.780 | >35 | 3.5 / 0.75 | 133.059 |

a = 0.75 × cement × 0.65 × 44.01/56.077.

## Hand totals (kg CO₂)

**Carbonation**, per m³: in use, years 1–60, a × 3.3333 × k√60 / 1000 (the
0.6 m wall is never fully carbonated). At end of life the rest,
1 − 3.3333 × k√60 / 1000, is crushed into 50 mm spheres that carbonate as
`exposed` concrete (k 1.5 for 25–35, 1.0 for >35) for one year:
share 1 − ((50 − k)/50)³.

| Mix, exposure | In use per m³ | End of life per m³ |
|---|---|---|
| 5000 psi 0%, indoors | 25.784 | 12.282 |
| 6000 psi 0%, indoors | 15.883 | 9.402 |
| 5000 psi 30% FA, buried | 3.251 | 10.711 |
| 6000 psi 30% FA, indoors | 12.025 | 7.118 |
| 6000 psi 30% FA, buried | 2.577 | 7.673 |

| System | A1–A3 | A4 | C4 (Tally C2–C4) | Biogenic declared = uptake | Carbonation in use | Carbonation end of life | Whole series co2 |
|---|---|---|---|---|---|---|---|
| Timber | 4,937,286.7 | 271,526 | 1,801,736 | 2,209,730.9 | −121,901.6 | −70,363.4 | **4,608,552.8** |
| Steel | 5,690,009.8 | 55,132 | 435,976 | 3,499.9 | −98,916.4 | −76,304.1 | **6,002,397.4** |
| Concrete | 5,370,007.2 | 50,284 | 477,764 | 3,505.9 | −129,729.0 | −76,833.3 | **5,687,987.0** |

The per-mix carbonation totals above were checked against DLCA's
`timeline()`; they agree to 0.1 kg. The thesis −1/+1 sheet credits
2,202,731 kg for the timber system (`A1-A4 -1`), 7,000 kg less than the
declared 2,209,730.9 here.
