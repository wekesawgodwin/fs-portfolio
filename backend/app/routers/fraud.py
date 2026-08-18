from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.ml.fraud import inference

router = APIRouter(prefix="/api/v1/fraud", tags=["fraud detection"])


class ClaimScoreRequest(BaseModel):
    claim: dict[str, str | int | float | None] = {}


@router.get("/model-comparison")
def model_comparison():
    return inference.load_model_comparison()


@router.get("/feature-importance")
def feature_importance():
    return inference.load_boruta_results()


@router.get("/claims")
def claims_queue(limit: int = 25):
    claims = inference.load_test_claims()
    return {"claims": claims[:limit], "total": len(claims)}


@router.post("/predict")
def predict_claim(payload: ClaimScoreRequest):
    try:
        return inference.predict(payload.claim)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
