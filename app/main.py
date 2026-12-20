
from pathlib import Path

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException
import json

from app.schemas import (
    LFPredictionRequest,
    LFPredictionResponse,
    SelectivePredictionRequest,
    SelectivePredictionResponse
)

# Create FastAPI application
app = FastAPI(
    title="Extrusion Filter RUL Prediction API",
    description="Predicting Remaining Useful Life using LF and selective HF processing.",
    version="1.0.0"
)


# Locate and load the saved LF model
PROJECT_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = PROJECT_DIR / "Models" / "lf_rul_model.joblib"

lf_model = joblib.load(MODEL_PATH)

# Load the saved fusion and benefit selector models
FUSION_MODEL_PATH = PROJECT_DIR / "Models" / "fusion_rul_model.joblib"
SELECTOR_MODEL_PATH = PROJECT_DIR / "Models" / "benefit_selector_model.joblib"

fusion_model = joblib.load(FUSION_MODEL_PATH)
benefit_selector = joblib.load(SELECTOR_MODEL_PATH)

# Load selector feature column names
SELECTOR_FEATURES_PATH = PROJECT_DIR / "Models" / "benefit_selector_feature_columns.json"

with open(SELECTOR_FEATURES_PATH, "r") as file:
    selector_feature_columns = json.load(file)


# Load existing processed fusion features
FUSION_FEATURES_PATH = PROJECT_DIR / "Data" / "Processed" / "fusion_features.csv"

fusion_features_df = pd.read_csv(FUSION_FEATURES_PATH)



@app.post("/predict/lf", response_model=LFPredictionResponse)
def predict_lf(request: LFPredictionRequest):

    # Prepare the six LF sensor measurements
    input_data = pd.DataFrame([{
        "Motor Volt(V)": request.motor_volt,
        "Motor Amp(A)": request.motor_amp,
        "Feed Temp(C)": request.feed_temp,
        "Back Temp(C)": request.back_temp,
        "Middle Temp(C)": request.middle_temp,
        "Front Temp(C)": request.front_temp
    }])

    # Generate RUL prediction
    prediction = lf_model.predict(input_data)[0]

    return LFPredictionResponse(
        predicted_rul=float(prediction),
        model_used="LF Ridge Regression"
    )



# LF features used by the benefit selector
lf_feature_columns = [
    "Motor Volt(V)",
    "Motor Amp(A)",
    "Feed Temp(C)",
    "Back Temp(C)",
    "Middle Temp(C)",
    "Front Temp(C)"
]

# HF features used by the fusion model
hf_feature_columns = [
    "current_mean",
    "current_std",
    "current_min",
    "current_max",
    "current_median",
    "current_rms",
    "current_range",
    "current_mad"
]


# Reproduce Notebook 09 selector feature engineering
def create_selector_features(data):

    data = data.sort_values(
        ["run_id", "window_id"]
    ).copy()

    feature_data = data[["run_id", "window_id"]].copy()

    for column in lf_feature_columns:

        grouped = data.groupby("run_id")[column]

        previous = grouped.shift(1)

        rolling_mean = grouped.transform(
            lambda x: x.shift(1).rolling(
                window=5, min_periods=1
            ).mean()
        )

        rolling_std = grouped.transform(
            lambda x: x.shift(1).rolling(
                window=5, min_periods=2
            ).std()
        )

        feature_data[column] = data[column].values
        feature_data[f"{column}_previous"] = (
            previous.fillna(data[column])
        )
        feature_data[f"{column}_rolling_mean_5"] = (
            rolling_mean.fillna(data[column])
        )
        feature_data[f"{column}_rolling_std_5"] = (
            rolling_std.fillna(0)
        )
        feature_data[f"{column}_change"] = (
            data[column] - previous
        ).fillna(0)

    feature_data["history_count"] = (
        data.groupby("run_id")
        .cumcount()
        .clip(upper=5)
        .values
    )

    return feature_data.reset_index(drop=True)


# Selective LF/HF prediction endpoint
@app.post(
    "/predict/selective",
    response_model=SelectivePredictionResponse
)
def predict_selective(request: SelectivePredictionRequest):

    # Find all recorded windows belonging to the requested run
    run_data = fusion_features_df[
        fusion_features_df["run_id"] == request.run_id
    ].copy()

    if run_data.empty:
        raise HTTPException(
            status_code=404,
            detail="Run ID was not found."
        )

    # Find the requested window
    target_mask = run_data["window_id"] == request.window_id

    if not target_mask.any():
        raise HTTPException(
            status_code=404,
            detail="Window ID was not found in the requested run."
        )

    # Prepare the six submitted LF measurements
    submitted_lf = {
        "Motor Volt(V)": request.motor_volt,
        "Motor Amp(A)": request.motor_amp,
        "Feed Temp(C)": request.feed_temp,
        "Back Temp(C)": request.back_temp,
        "Middle Temp(C)": request.middle_temp,
        "Front Temp(C)": request.front_temp
    }

    # Verify submitted measurements against the recorded window
    recorded_lf = run_data.loc[
        target_mask, lf_feature_columns
    ].iloc[0]

    if not all(
        abs(float(submitted_lf[col]) - float(recorded_lf[col])) <= 0.01
        for col in lf_feature_columns
    ):
        raise HTTPException(
            status_code=400,
            detail="Submitted LF measurements do not match the recorded run/window."
        )

    # Use the submitted LF measurements for the requested window
    for column, value in submitted_lf.items():
        run_data.loc[target_mask, column] = value

    # Generate the 31 selector features
    selector_features_df = create_selector_features(run_data)

    # Predict benefit scores for every window in this run
    X_selector = selector_features_df[
        selector_feature_columns
    ]

    predicted_benefits = benefit_selector.predict(X_selector)

    selector_features_df["predicted_benefit"] = predicted_benefits

    # Apply the same per-run ranking policy used in Notebook 09
    selector_features_df = selector_features_df.sort_values(
        "window_id"
    ).reset_index(drop=True)

    selector_features_df["benefit_rank"] = (
        selector_features_df["predicted_benefit"]
        .rank(method="first", ascending=False)
    )

    quota = round(
        len(selector_features_df) * request.budget / 100
    )

    selector_features_df["selected"] = (
        selector_features_df["benefit_rank"] <= quota
    )

    # Determine whether the requested window was selected
    target_decision = selector_features_df[
        selector_features_df["window_id"] == request.window_id
    ].iloc[0]

    hf_selected = bool(target_decision["selected"])
    predicted_benefit = float(target_decision["predicted_benefit"])

    # Prepare the LF input
    lf_input = pd.DataFrame([submitted_lf])

    if hf_selected:

        # Retrieve the stored HF features for the requested window
        target_hf = run_data.loc[
            target_mask, hf_feature_columns
        ].iloc[0]

        fusion_input = pd.DataFrame([{
            **submitted_lf,
            **target_hf.to_dict()
        }])

        prediction = fusion_model.predict(fusion_input)[0]
        model_used = "LF + HF Ridge Regression"

    else:

        prediction = lf_model.predict(lf_input)[0]
        model_used = "LF Ridge Regression"

    return SelectivePredictionResponse(
        predicted_rul=float(prediction),
        hf_selected=hf_selected,
        predicted_benefit=predicted_benefit,
        model_used=model_used
    )