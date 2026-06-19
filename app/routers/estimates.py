"""
Estimate endpoint. Accepts a structured takeoff (produced by the extraction
step) and returns a deterministically priced estimate. No prices are ever sent
to or received from the LLM.
"""

from fastapi import APIRouter, Depends

from ..deps import current_user
from ..engine.models import Takeoff, Estimate
from ..engine.pricebook import load_pricebook
from ..engine.pricing_engine import PricingEngine
from ..services import bigquery, firestore

router = APIRouter(prefix="/estimates", tags=["estimates"])


@router.post("", response_model=Estimate)
async def create_estimate(takeoff: Takeoff, user: dict = Depends(current_user)) -> Estimate:
    pricebook = load_pricebook(tenant=user["tenant"])
    estimate = PricingEngine(pricebook).price(takeoff)

    # Best-effort persistence; never block the response on telemetry.
    firestore.save_estimate(user["tenant"], takeoff.project_id, estimate)
    bigquery.log_estimate(user["tenant"], takeoff, estimate)
    return estimate
