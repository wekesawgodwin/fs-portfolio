from fastapi import APIRouter, HTTPException

from app.ml.market import inference

router = APIRouter(prefix="/api/v1/market", tags=["market forecasting"])


@router.get("/gold")
def gold():
    try:
        return inference.get_gold_snapshot()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/stock/{symbol}")
def stock(symbol: str):
    try:
        return inference.get_stock_snapshot(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=str(exc)) from exc
