"""POST /predict/degradation: the tyre lap-time baseline, through the same code the copilot's tool
uses, so the UI and the copilot can never disagree about a prediction."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from vista.copilot.tools import ToolRegistry
from vista_api.deps import get_copilot_tools
from vista_api.schemas import DegradationOut, DegradationRequest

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
