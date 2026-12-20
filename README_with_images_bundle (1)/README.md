# Learning When High-Frequency Current Improves Filter-Failure Forecasts

**Remaining Useful Life (RUL) prediction for polymer extrusion filters**

An individual research project investigating whether high-frequency (HF) electrical-current measurements improve the prediction of extrusion-filter Remaining Useful Life, and whether HF processing can be allocated selectively to windows where it is expected to add value.

---

## Project overview

Polymer extrusion filters can fail through **clogging** or **bursting**. Predicting their Remaining Useful Life (RUL) can help anticipate filter failure and support maintenance decisions.

This project studies two sensor streams with different sampling rates:

- **Low-frequency (LF) measurements:** extruder electrical and temperature parameters sampled at 1 Hz.
- **High-frequency (HF) measurements:** electrical current sampled at 1 kHz.

The work develops and evaluates:

1. An LF-only RUL prediction model.
2. An LF + HF sensor-fusion RUL prediction model.
3. A benefit selector that estimates, using LF history only, whether HF information is likely to reduce prediction error.
4. Three selective-processing policies that allocate different HF-processing budgets.

The main finding is that **adding HF current did not consistently improve RUL forecasting on unseen experimental runs**. The best selective result was only marginally better than the LF-only baseline, and the benefit-based selector did not generalize reliably. The project therefore demonstrates and evaluates a selective-processing framework without claiming a validated improvement.

## Research question

> Does high-frequency current improve RUL forecasting, and can it be processed selectively when it is likely to add value?

### Objectives

- Establish an LF-only RUL baseline.
- Convert the 1 kHz current signal into compact one-second window features.
- Compare LF-only and LF + HF sensor-fusion models.
- Train a benefit selector using LF-history features and out-of-fold (OOF) model predictions.
- Evaluate benefit-based, uncertainty-based, and fixed-interval HF-processing policies on held-out runs.

---

## Dataset

<p align="center">
  <img src="project_readme_images/dataset-overview.webp" alt="Dataset composition, file structure, and temporal alignment" width="760">
</p>
The project uses the **University of Melbourne – Extrusion Filter RUL Dataset**.

- 60 run-to-failure experiments.
- 42 filter-clogging runs and 18 filter-bursting runs.
- LF extruder parameters sampled at 1 Hz.
- HF electrical current sampled at 1 kHz.
- Failure labels include run ID, failure mode, and experiment lifetime.
- Target variable: Remaining Useful Life in seconds.

**Dataset record:** [Zenodo record 20710452](https://zenodo.org/records/20710452)  
**Associated publication DOI:** [10.1016/j.dib.2026.113254](https://doi.org/10.1016/j.dib.2026.113254)

The dataset should be obtained from its original source. Check the dataset's terms before redistributing raw data in a public repository.

## Methodology

### Overall project workflow

The diagram below summarizes the complete pipeline, from the raw dataset and preprocessing through LF and HF model development, benefit-selector training, and the final prediction system.

<p align="center">
  <img src="project_readme_images/overall-project-workflow.webp" alt="Overall project workflow" width="620">
</p>
### 1. Data verification and preprocessing

The raw LF parameters, HF current signals, and run labels were loaded and checked across all 60 experiments. The preprocessing workflow inspected data types, missing values, timestamp ordering, sampling intervals, duplicate timestamps, and sensor values.

Elapsed time was calculated relative to each experiment's start. Valid recorded samples were preserved while data quality and sampling coverage were examined.

### 2. RUL construction

For each LF observation, RUL was constructed as:

$$
\mathrm{RUL}(t) = \mathrm{Lifetime} - \mathrm{ElapsedTime}(t)
$$

The resulting target was checked for non-negative values and non-increasing behavior within each run. The final recorded RUL does not always equal zero because sensor recording can finish before the lifetime recorded in the labels.

### 3. HF current feature extraction

The 1 kHz current signal was divided into one-second windows. Eight statistical features were extracted from each window:

- Mean
- Standard deviation
- Minimum
- Maximum
- Median
- Root mean square (RMS)
- Range
- Median absolute deviation (MAD)

Window sample count and coverage were also tracked. Windows with fewer than 900 samples were flagged as insufficient.

LF measurements were aggregated by run and one-second window, then aligned with HF features using `run_id` and `window_id`.

The final aligned fusion dataset contained **27,599 run-window observations**.

### 4. LF-only baseline

Six LF features were used:

- Motor voltage
- Motor current
- Feed temperature
- Back temperature
- Middle temperature
- Front temperature

Ridge Regression, Random Forest, and HistGradientBoosting were compared using five-fold GroupKFold cross-validation. Complete runs were kept within a single fold to reduce run-level data leakage.

The final held-out split used **48 training runs and 12 test runs**. The test runs were:

`[4, 14, 16, 20, 31, 33, 36, 43, 47, 50, 56, 60]`

### 5. Sensor-fusion model

The fusion model used the six LF features together with the eight HF window features. LF-only and fusion models were evaluated using the same run-level split.

The final LF and fusion RUL predictors were both Ridge Regression models. Their input feature sets differ.

### 6. Benefit selector and selective processing

#### Prediction-time workflow

At prediction time, LF measurements are used by both the LF RUL model and the benefit selector. The selection policy determines whether to keep the LF prediction or process HF current and use the fusion model.

<p align="center">
  <img src="project_readme_images/prediction-time-workflow.webp" alt="Prediction-time workflow" width="560">
</p>
The benefit selector was trained to estimate the reduction in absolute RUL prediction error expected from using fusion instead of the LF-only model.

For a training window, the benefit target was calculated from OOF predictions:

$$
\text{MAE Benefit} = |\text{LF Error}| - |\text{Fusion Error}|
$$

A positive value means the fusion prediction had lower absolute error for that window; a negative value means it had higher error.

The selector uses **31 LF-history features only**. It does not use HF measurements, actual RUL, failure mode, or future measurements as selector inputs.

The final benefit selector is a HistGradientBoosting regressor. Three policies were evaluated at HF-processing budgets of 10%, 25%, 50%, and 75%:

- **Benefit-based:** ranks windows by predicted benefit and selects the highest-ranked windows within each run's quota.
- **Uncertainty-based:** ranks windows using disagreement across 100 bootstrap LF models.
- **Fixed-interval:** distributes HF processing at regular intervals within each run.

The implemented policies use retrospective per-run ranking. They require the set of windows in a recorded run to allocate the per-run quota, so they are **not equivalent to a fully online policy for incoming live sensor data**.

---

## Models

| Component | Model | Inputs | Output / role |
|---|---|---|---|
| LF RUL model | Ridge Regression | 6 LF features | RUL prediction; baseline and fallback |
| Fusion RUL model | Ridge Regression | 6 LF + 8 HF features | RUL prediction when HF is selected |
| Benefit selector | HistGradientBoosting Regressor | 31 LF-history features | Estimated MAE benefit from HF |

The selector does not predict RUL. It estimates the potential benefit of HF processing; the selection policy then determines whether the fusion model or LF-only model is used.

---

## Results

### LF baseline model selection

Run-averaged cross-validation MAE:

| Model | CV MAE (seconds) |
|---|---:|
| Ridge Regression | **178.6** |
| HistGradientBoosting | 188.5 |
| Random Forest | 201.1 |

Ridge Regression was selected for the final LF RUL model.

### Sensor-fusion comparison

| Model | LF-only CV MAE | LF + HF CV MAE | Held-out LF MAE | Held-out fusion MAE |
|---|---:|---:|---:|---:|
| Ridge Regression | 176.592 | 173.318 | 180.310 | 184.432 |
| Random Forest | 191.505 | 186.068 | 169.252 | 159.191 |
| HistGradientBoosting | 179.869 | 180.376 | 164.519 | 157.344 |

HF effects were model-dependent. Although fusion reduced cross-validation MAE for Ridge and Random Forest, it did not improve the held-out Ridge result. The final deployed comparison uses Ridge for both LF-only and fusion prediction.

### Selective-processing results

Run-averaged MAE on 12 held-out runs (4,516 windows); lower is better.

| HF budget | Benefit-based | Uncertainty-based | Fixed-interval |
|---:|---:|---:|---:|
| 0% (LF-only reference) | 180.310 | 180.310 | 180.310 |
| 10% | 180.702 | **180.246** | 180.881 |
| 25% | 181.258 | 180.533 | 181.159 |
| 50% | 182.121 | 182.068 | 182.829 |
| 75% | 183.278 | 183.162 | 183.832 |
| 100% (continuous fusion reference) | 184.432 | 184.432 | 184.432 |

The best selective result was the uncertainty-based policy at a 10% HF budget: **180.246 seconds**, only **0.064 seconds** lower than the LF-only baseline of 180.310 seconds.

The benefit-based policy did not outperform the LF-only baseline at the evaluated budgets. Overall, the experiments did not establish a robust selective-processing improvement on unseen runs. Increasing the HF budget often worsened held-out MAE.

### Interpretation and limitations

- The value of HF current was inconsistent across model families and evaluation runs.
- The benefit selector did not reliably identify windows where fusion would improve prediction on unseen runs.
- The test set contains 12 independent experimental runs; conclusions should be interpreted in light of the dataset's limited number of runs.
- Per-run top-k selection is retrospective and is not a live, online allocation strategy.
- HF-processing percentage is a workload proxy, not a direct measurement of energy consumption, latency, or monetary cost.
- A threshold-and-budget-aware online policy was proposed as future work; it was **not implemented or evaluated** in this project.

---

## Prediction API

A FastAPI application is included as a demonstration of the trained models.

| Endpoint | Purpose |
|---|---|
| `POST /predict/lf` | Predict RUL using the LF-only model. |
| `POST /predict/selective` | Estimate HF benefit, apply the configured per-run budget policy, and return an LF or fusion RUL prediction. |

The selective endpoint uses the recorded run/window context and stored project data to construct the selector's LF-history features and apply the per-run ranking policy. It is a demonstration using the project data, **not a live sensor-stream integration**.

### Run locally

1. Clone the repository:

   ```bash
   git clone <YOUR_REPOSITORY_URL>
   cd <YOUR_REPOSITORY_FOLDER>
   ```

2. Create and activate a virtual environment:

   ```bash
   python -m venv .venv
   ```

   Windows PowerShell:

   ```powershell
   .venv\Scripts\Activate.ps1
   ```

   macOS / Linux:

   ```bash
   source .venv/bin/activate
   ```

3. Install the Python packages required by the FastAPI application and its model dependencies in your environment.

4. Make sure the required processed data and trained model files are present in the locations expected by the application.

5. Start the API from the repository root:

   ```bash
   uvicorn app.main:app --reload
   ```

6. Open the interactive API documentation:

   [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

See `app/schemas.py` for the request and response schemas.

---

## Repository structure

```text
polymer-extrusion-filter-rul/
│
├── app/
│   ├── main.py
│   └── schemas.py
│
├── Data/
│   ├── Raw/
│   │   ├── Extruder_Current/
│   │   └── Extruder_Parameters/
│   │
│   └── Processed/
│       ├── Current/
│       │   ├── current_window_features.csv
│       │   └── Run*_current_cleaned.csv
│       │
│       ├── Parameters/
│       │   └── Run*_parameters_cleaned.csv
│       │
│       ├── RUL/
│       │   └── Run*_rul.csv
│       │
│       └── fusion_features.csv
│
├── Models/
│   ├── lf_rul_model.joblib
│   ├── fusion_rul_model.joblib
│   ├── benefit_selector_model.joblib
│   └── benefit_selector_feature_columns.json
│
├── Notebooks/
│   ├── 01_data_loading_and_verification.ipynb
│   ├── 02_data_cleaning_and_preprocessing.ipynb
│   ├── 03_exploratory_data_analysis.ipynb
│   ├── 04_rul_construction.ipynb
│   ├── 05_low_frequency_baseline.ipynb
│   ├── 06_high_frequency_processing.ipynb
│   ├── 07_sensor_fusion.ipynb
│   ├── 08_selective_processing.ipynb
│   └── 09_model_evaluation_and_comparison.ipynb
│
├── docs/
│   └── Polymer_Extrusion_Filter_RUL_Presentation.pptx
│
└── README.md
```

The `Results/figures/` and `Results/tables/` directories are suggested organizational folders; include the actual exported plots and tables there if you want them available outside the notebooks. The `docs/` directory keeps the final academic presentation with the repository documentation.

## Future work

### Proposed online selection approach

The following diagram illustrates a proposed threshold-and-budget-aware policy for live data. It is a future-work concept and was **not implemented or evaluated** in this project. Each incoming window would be assessed using predicted benefit, then checked against the remaining HF budget.

<p align="center">
  <img src="project_readme_images/proposed-online-selection.webp" alt="Proposed online threshold and budget-aware selection approach" width="560">
</p>
Potential next steps include:

- Collecting more independent run-to-failure experiments.
- Investigating richer temporal and failure-aware features.
- Developing a truly online selection policy that evaluates each incoming window without requiring future windows from the run.
- Combining a predicted-benefit threshold with a dynamic HF budget.
- Measuring actual processing latency, energy consumption, and computational cost.
- Evaluating whether the selector's predicted benefit is sufficiently calibrated for decision-making.

## Citation

If you use the dataset, cite its associated publication and follow the citation instructions provided on the [Zenodo dataset record](https://zenodo.org/records/20710452).

**Associated publication DOI:** https://doi.org/10.1016/j.dib.2026.113254
