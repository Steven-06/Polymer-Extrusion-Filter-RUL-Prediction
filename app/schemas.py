
from pydantic import BaseModel
from typing import Literal


class LFPredictionRequest(BaseModel):
    motor_volt: float
    motor_amp: float
    feed_temp: float
    back_temp: float
    middle_temp: float
    front_temp: float


class LFPredictionResponse(BaseModel):
    predicted_rul: float
    model_used: str



class SelectivePredictionRequest(BaseModel):
    motor_volt: float
    motor_amp: float
    feed_temp: float
    back_temp: float
    middle_temp: float
    front_temp: float

    run_id: int
    window_id: int
    budget: Literal[10, 25, 50, 75] = 25


class SelectivePredictionResponse(BaseModel):
    predicted_rul: float
    hf_selected: bool
    predicted_benefit: float
    model_used: str