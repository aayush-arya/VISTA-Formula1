"""POST /predict/degradation: the tyre lap-time baseline, through the same code the copilot's tool
uses, so the UI and the copilot can never disagree about a prediction."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from vista.copilot.tools import ToolRegistry
from vista_api.deps import get_copilot_tools
from vista_api.schemas import DegradationOut, DegradationRequest, SafetyCarOut, SafetyCarRequest

router = APIRouter(prefix="/predict", tags=["predict"])

_STATUS = {"not_found": 404, "unavailable": 503, "invalid": 422}


@router.post(
    "/degradation",
    response_model=DegradationOut,
    summary="Predicted lap-time delta for a driver's tyre",
    description=(
        "Predicted lap time minus the race's reference pace, in seconds, from a DEVELOPMENT "
        "BASELINE (linear regression on tyre age, race progress, compound and rainfall). It is "
        "not a validated tyre-degradation rate: see docs/model_cards/tyre_baseline.md. The model "
        "is never fitted on the held-out race."
    ),
    responses={
        404: {"description": "Unknown race, driver or lap"},
        503: {"description": "No model could be fitted from the available data"},
    },
)
def predict_degradation(
    body: DegradationRequest, tools: Annotated[ToolRegistry, Depends(get_copilot_tools)]
) -> DegradationOut:
    result = tools.call("predict_degradation", body.model_dump())
    if not result.ok:
        status = _STATUS.get(result.error_kind or "invalid", 422)
        raise HTTPException(status_code=status, detail=result.error or "prediction failed")
    return DegradationOut(**result.data)


@router.post(
    "/safety-car",
    response_model=SafetyCarOut,
    summary="Rough chance that a safety car starts in the next laps",
    description=(
        "A ROUGH PRIOR from a development model fitted on a handful of safety cars (logistic on "
        "race progress and a yellow flag on the previous lap). It is not a forecast and says "
        "nothing about how long a safety car will last: see docs/model_cards/safety_car.md. The "
        "model is never fitted on the held-out race, and is refused when it saw too few events."
    ),
    responses={
        404: {"description": "Unknown race or lap"},
        503: {"description": "No usable safety-car model (not enough real safety-car data)"},
        422: {"description": "Invalid request, or the lap is the last of the race"},
    },
)
def predict_safety_car(
    body: SafetyCarRequest, tools: Annotated[ToolRegistry, Depends(get_copilot_tools)]
) -> SafetyCarOut:
    result = tools.call("predict_safety_car", body.model_dump())
    if not result.ok:
        status = _STATUS.get(result.error_kind or "invalid", 422)
        raise HTTPException(status_code=status, detail=result.error or "prediction failed")
    return SafetyCarOut(**result.data)
