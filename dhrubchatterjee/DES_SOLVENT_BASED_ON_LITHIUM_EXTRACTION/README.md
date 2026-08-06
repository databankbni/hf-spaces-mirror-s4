---
title: DES Lithium Recovery Predictor
emoji: ⚗
colorFrom: green
colorTo: blue
sdk: gradio
sdk_version: 6.18.0
app_file: app.py
pinned: false
license: mit
short_description: Li recovery from batteries using DES and ML
---

# DES Lithium Recovery Predictor

A machine learning application for predicting and optimising lithium recovery from spent lithium-ion batteries using Deep Eutectic Solvents (DES). Built on a physics-constrained stacking ensemble with VFT-aware features and Shrinking Core Model kinetics.

---

## What It Does

The tool takes a DES formulation and process conditions as inputs, runs them through trained ML models, and returns predicted physicochemical properties alongside estimated lithium and co-metal recovery rates. It also surfaces sensitivity analysis, kinetic profiles, uncertainty estimates, and downstream processing economics — all in one interface.

---

## The Model

### Architecture

The prediction engine is a stacking ensemble (Ensemble v6) trained on published DES leaching data. Five targets are predicted:

| Target | R-squared | Notes |
|--------|-----------|-------|
| Viscosity (cP) | 0.918 | VFT-informed; large range 5-1800 cP |
| Density (kg/m3) | 0.9994 | |
| pH acidity | 0.9992 | |
| Reduction potential (V vs SHE) | 0.9946 | |
| Li extraction score (0-100) | 0.849 | Composite leaching performance index |

### Feature Engineering

Each prediction uses 35 features built from the HBA and HBD identities, process conditions, and molecular descriptors:

- Label-encoded HBA and HBD identities
- Molar ratio, temperature, water content
- Binary flags for Li-selective HBAs and HBDs
- Molecular descriptors from the HBA and HBD (RDKit-derived, cached)
- VFT temperature features: 1/(T - T0) for T0 = 150, 165, 180, 200 K
- Interaction terms: (1/T) x water, (1/(T-165)) x water, water squared, (T/300) x water

The VFT (Vogel-Fulcher-Tammann) features capture the non-Arrhenius viscosity behaviour of DES systems, which is critical for accurate transport property prediction.

### Physics-Constrained Recovery Calculation

Raw ML predictions feed into a physics-based recovery formula rather than being used directly:

```
Li Recovery = bench x S_chem x S_T x S_visc x S_water x S_sl x coord x NORM
```

Where:

- **bench** — literature maximum recovery for the selected cathode type under optimal conditions
- **S_chem** — chemical driving force from pH and reduction potential
- **S_T** — Shrinking Core Model conversion: X(t) = 1 - (1 - k_T x t)^3, with Arrhenius k_T (Ea = 35 kJ/mol)
- **S_visc** — viscosity penalty on mass transfer (exponential decay, fitted to Wang 2024 EES Fig. 4)
- **S_water** — water content correction (optimum near 10 mol% water)
- **S_sl** — solid-to-liquid ratio factor
- **coord** — Li-selectivity coordination factor from the ML extraction score
- **NORM** — calibration constant ensuring reference conditions reproduce benchmark literature values

### Uncertainty Quantification

Monte Carlo propagation with 500 samples per prediction, using RMSE values from 5-fold cross-validation:

| Prediction | RMSE |
|------------|------|
| Viscosity | 109 cP |
| pH | 0.06 |
| Reduction potential | 0.035 V |
| Li extraction score | 8.5 pts |

---

## Inputs

### DES Composition

| Input | Description |
|-------|-------------|
| HBA | Hydrogen bond acceptor (144 options, or full list of 167) |
| HBD | Hydrogen bond donor (167 options, or filtered Li-selective list) |
| Molar ratio HBA:HBD | 0.05 to 10 |
| Water content (mol fraction) | 0.0 to 0.5 |

### Process Conditions

| Input | Options |
|-------|---------|
| Temperature (C) | 40 to 120 |
| Battery source / cathode type | NMC811, NMC622, NMC111, NCA, LCO, LFP, LMO, Mixed black mass, Pouch cell, EV module |
| Oxidant / reductant | None, H2O2 (2 vol%), L-Ascorbic acid (5 wt%), H2O2 + Ascorbic, Citric acid, Al/Cu metal, FeSO4 |
| Thermal or sonochemical assist | Conventional, Microwave (1200W), Microwave + DES (160W), Ultrasound, Microwave + Ultrasound, UV irradiation |
| Solid-to-liquid ratio | 1:10, 1:20, 1:50, 1:100 |
| Pretreatment | None, Calcination (500C), Mechanical crushing, Calcination + crushing, Sieving (<75 um) |
| Leaching time | 15, 30, 60, 90, 120, 180, 300 min |

---

## Tabs

### 1. Li Recovery
Main prediction dashboard. Shows a gauge of Li recovery vs benchmark, co-metal (Co, Ni, Mn) differential recovery, sensitivity analysis showing how each process lever shifts recovery, and Monte Carlo uncertainty distributions for viscosity and Li score.

### 2. Deep Analysis
Process optimisation maps including a temperature vs water content process window, molar ratio vs temperature heatmap, SCM-based leaching kinetics curves for all four metals, and a DES comparison table across alternative HBAs for the current HBD.

### 3. DES Properties
Predicted physicochemical profile: viscosity, density, pH, reduction potential, Li extraction score, water content, and pKa1. Radar chart comparing the current DES against the Li-ideal zone.

### 4. Feature Importance
Bar charts showing the 15 most important features for each of the five model targets, plus an aggregated mean importance chart across all models.

### 5. Property Sweep
Temperature sweep from 5C to 105C showing how all five predicted properties vary, including water content correction curves and the VFT viscosity profile.

### 6. Reuse Simulator
Cycle degradation model for DES reuse. Tracks Li recovery efficiency and cumulative recovery across multiple leaching cycles as the solvent degrades. Configurable for regeneration method, cycle count, operating temperature, and target purity.

### 7. DES Ranker
Multi-objective ranking of DES candidates weighted by user-defined priorities for Li recovery, Co recovery, and green chemistry score. Pareto frontier and bubble chart views.

### 8. Recommendations
Automated suggestions for HBA, HBD, temperature, assist mode, and oxidant based on current conditions and model predictions.

### 9. Advanced Analysis
Full breakdown for a selected downstream recovery route (Na2CO3 precipitation, Li3PO4 precipitation, Solvent extraction, Nanofiltration membrane, Evaporation crystallisation):

- Selectivity of Li vs Co/Ni/Mn based on activation energy hierarchy
- Impurity co-dissolution levels for Al, Cu, Fe
- Energy consumption breakdown: heating, mixing, CO2 equivalent
- Downstream recovery yield and purity
- Full Monte Carlo uncertainty propagation across all four ML predictions
- pH evolution profile over leaching time

---

## Cathode Benchmarks

All benchmark values come from peer-reviewed literature under optimal DES conditions:

| Cathode | Max Li Recovery | Reference |
|---------|-----------------|-----------|
| NMC811 | 95% | Wang 2024, EES |
| NMC622 | 94% | Literature consensus |
| NMC111 | 93% | Wang 2024, EES |
| NCA | 94% | Hua 2022 |
| LCO | 98% | Chenthamara and Gardas 2024 |
| LFP | 97% | Golmohammadzadeh 2018 |
| LMO | 93% | Chen 2022, Sep. Purif. Tech. |
| Mixed black mass | 88% | Literature average |
| Li-ion pouch cell | 91% | Literature average |
| EV battery module | 86% | Literature average |

Note: benchmark values come from different reference conditions per cathode type. Cross-cathode recovery comparisons are not reliable. Use this tool for within-cathode optimisation only.

---

## Key Literature

- Wang et al. 2024, Energy and Environmental Science — NMC/NCA DES leaching, VFT viscosity
- Hua et al. 2022 — NCA with ChCl:PA
- Chenthamara and Gardas 2024 — LCO high recovery
- Golmohammadzadeh et al. 2018 — LFP with ChCl:OA
- Chen et al. 2022, Separation and Purification Technology — LMO kinetics
- Peeters et al. 2020 — H2O2 and Al/Cu oxidant effects, Co/Li recovery from NMC/LCO
- Xu et al. 2021 — Microwave-assisted DES leaching (96% Li+Mn in 15 min)
- Abbott et al. — Ultrasound-assisted DES, cavitation enhancement
- Kim 2020, J. Power Sources — Particle size distribution

---

## Tech Stack

- Python 3.10
- Gradio 6.18.0
- Plotly (interactive charts)
- scikit-learn / XGBoost (stacking ensemble)
- NumPy, Pandas
- SciPy (VFT curve fitting)

---

## Requirements

Create a `requirements.txt` in your Space with at minimum:

```
gradio==6.18.0
numpy
pandas
plotly
scikit-learn
xgboost
scipy
```

---

## Limitations

- The model is trained on published DES leaching literature. Predictions for HBA/HBD combinations with no published data rely on molecular descriptor extrapolation and carry higher uncertainty.
- Cross-cathode recovery comparisons are unreliable due to different reference conditions per benchmark.
- The SCM kinetics use a uniform apparent activation energy (35 kJ/mol). Cathode differentiation is via the pre-exponential k0 scale factor only.
- Water content optimum near 10 mol% is based on the VFT viscosity model and may differ for unusual HBA/HBD pairs.
- MC uncertainty bars reflect model prediction error only, not experimental reproducibility.
