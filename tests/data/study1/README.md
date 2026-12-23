# Thesis Study 1 inventory (real data)

`study1_materials.json` is Study 1 of Khajah (2023), *master's thesis*,
Chapter 2: 1 kg of each of 12 construction materials, modules A1–A3 and B1
(biogenic regrowth and concrete carbonation), written as a DLCA
`BuildingInventory` (schema version 3). It was added on the review branch
`review-fk` for the internal review (record 0024) and is run by
`review/fk/study1/study1_materials.ipynb`.

**Unlike `tests/data/inventories/`, these numbers are not illustrative.**
They come from the thesis inventory `material_ghg_inventory_2_2.csv`
(DLCA-Transparency repository, `DLCA_package/materials/`), which holds kg of
CO₂, CH₄ and N₂O per kg of material from Ecoinvent v3 processes (thesis
Tables 2-1 to 2-3). No test loads this folder; the example-inventory tests
are unchanged.

The file is made by `review/fk/study1/csv_to_inventory.py` and validated
with `BuildingInventory` before it is written.

| File | Schema | What it is |
|---|---|---|
| `study1_materials.json` | `BuildingInventory` | 12 materials × 1 kg, three assemblies |

## Mapping from the thesis CSV

| Thesis | DLCA input |
|---|---|
| One row per material, 1 kg | One `Material`, `quantity` 1, `unit` `kg` |
| Name suffix `_structure`, `_finishing`, `_insulation` | Assemblies `Structure`, `Finishing`, `Insulation` |
| `kgCO2`, `kgCH4`, `kgN2O` in year 0 | `modules.A1-A3`: `co2`, `ch4`, `n2o` |
| CH₄ (thesis `fossil_CH4 = False`: no CH₄ oxidised to CO₂) | All CH₄ under `ch4` (non-fossil). The optional `ch4_fossil` is not used, although the CSV has a `kgCH4_fossil` column |
| `kg CO2e/kg` (carbon content × 44/12) | `biogenic.co2` |
| Cherubini regrowth, `Rotation Period` 40, 5, 40, 75 | `biogenic.regrowth` `gaussian`, `rotation` as an integer |
| Annual crops (straw, hemp), rotation 1 yr, all uptake in year 1 | `biogenic.regrowth` `instant`: all uptake in year 0 (Gaussian needs a rotation ≥ 2) |
| Concrete: 25 MPa, 282 kg/m³ CEM I, 2,400 kg/m³; a 74.7 mm cube, four sides exposed, XC I (800 ppm) | `carbonation`: `strength_class` `25-35`, `cement` 282, one surface of 4 × 0.0747² = 0.022314 m² per kg, `indoors`, cover `none`, `volume` 1/2400 m³ per kg |
| No end of life (Study 1 stops at B1) | `end_of_life` `radius` 50 mm, 1 year: required by the schema; empty here (below) |
| Building lifespan 60 yr | `study_period` 60 |

## Materials (kg per kg of material)

| Assembly / material | A1–A3 co2 / ch4 / n2o | Biogenic |
|---|---|---|
| Structure / Steel | 2.237179 / 0.00641 / 0.0000399 | none |
| Structure / Concrete | 0.151083 / 0.000142 / 0.00000119 | none; carbonation |
| Structure / Glulam | 1.283689 / 0.00111 / 0.0000401 | 1.83, gaussian 40 yr |
| Structure / Bamboo | 1.199827 / 0.00204 / 0.0000415 | 1.83, gaussian 5 yr |
| Structure / OSB | 1.158699 / 0.00200 / 0.0000267 | 1.83, gaussian 40 yr |
| Finishing / Mineral plaster | 0.648472 / 0.000646 / 0.00000363 | none |
| Finishing / Gypsum board | 0.308864 / 0.000560 / 0.0000122 | none |
| Finishing / Ceramic tiles | 0.428860 / 0.00150 / 0.0000223 | none |
| Finishing / Solid wood | 0.061396 / 0.000122 / 0.00000341 | 1.83, gaussian 75 yr |
| Finishing / Clay plaster | 0.029710 / 0.0000676 / 0.000000826 | none |
| Insulation / Straw | 0.063757 / 0.000109 / 0.000170 | 1.47, instant |
| Insulation / Hemp fibres | 0.220991 / 0.000702 / 0.0000417 | 1.65, instant |

## Hand totals

**A1–A3, all 12 kg:** co2 **7.792526 kg**, ch4 **0.0154086 kg**, n2o
**0.000403456 kg**.

**Biogenic declared:** 6 × 1.83 + 1.47 + 1.65 = **10.44 kg CO₂**; DLCA's
Gaussian is integrated and renormalised, so the whole amount is taken up
(the thesis code sampled the curve and took up 97.9–99.3 % for the Gaussian
materials).

**Carbonation** (a = uptake per m³ carbonated):

- a = 0.75 × 282 × 0.65 × 44.01/56.077 = **107.892 kg CO₂/m³**.
- k = 6.0 mm/√yr (`indoors`, 25–35 MPa, no cover). The carbonated volume is
  0.022314 m² × 6√t / 1000, capped at 1/2400 m³. The cap is reached at
  d = 18.67 mm, t = 9.69 years.
- Year 1: 107.892 × 0.022314 × 6 / 1000 = **0.014445 kg**. Fully carbonated
  in year 10: 107.892 / 2400 = **0.044955 kg CO₂ per kg** in module
  `carbonation-uptake`, years 1–10.
- End of life: nothing is left to carbonate, so `carbonation-eol` is
  **0 kg**.
