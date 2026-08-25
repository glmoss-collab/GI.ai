"""
Extract endpoint — the missing middle of the pipeline. Pulls an uploaded PDF from
private GCS, turns it into text with pdftotext, then asks Claude for a structured
takeoff constrained to the tenant pricebook's vocabulary (keys only, never prices).
The result is a Takeoff ready to hand straight to POST /estimates.

No price is ever sent to or returned by the model here. The takeoff is validated
against the pricebook before it leaves this endpoint, so an unpriceable item is
rejected with its exact key rather than exploding later in PricingEngine.
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..config import settings
from ..deps import current_user
from ..engine.models import Takeoff
from ..engine.pricebook import load_pricebook
from ..services import claude_extract, gcs, pdf_text

router = APIRouter(prefix="/extract", tags=["extract"])


class ExtractRequest(BaseModel):
    project_id: str
    object_path: str
    # QUICK is the production default (~95% of jobs). DETAILED math is not
    # implemented yet — requesting it returns 501 rather than silently
    # mislabeling QUICK pricing as DETAILED.
    mode: Literal["QUICK", "DETAILED"] = "QUICK"


@router.post("", response_model=Takeoff)
async def extract(req: ExtractRequest, user: dict = Depends(current_user)) -> Takeoff:
    # Tenant isolation: an object_path must live under the caller's tenant prefix,
    # or one tenant could read another's uploaded drawings.
    prefix = f"{user['tenant']}/"
    if not req.object_path.startswith(prefix):
        raise HTTPException(status_code=403, detail="object_path outside tenant scope")

    if req.mode == "DETAILED":
        raise HTTPException(
            status_code=501,
            detail=(
                "DETAILED mode is not yet supported — pricing still uses QUICK math. "
                "Retry with mode=QUICK, or wait for DETAILED engine + Rhodes golden (Gate D)."
            ),
        )

    try:
        data = gcs.download_bytes(req.object_path)
        text = pdf_text.pdf_bytes_to_text(data, timeout=settings.extract_timeout_s)
    except pdf_text.PdfExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    pricebook = load_pricebook(tenant=user["tenant"])
    try:
        takeoff = claude_extract.extract_takeoff(
            req.project_id, text, mode=req.mode, vocabulary=pricebook.vocabulary(),
        )
    except claude_extract.ExtractionError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    unknown = pricebook.unknown_items(takeoff)
    if unknown:
        raise HTTPException(
            status_code=422,
            detail={"error": "takeoff contains items the pricebook can't price", "unknown": unknown},
        )
    return takeoff
