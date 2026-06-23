"""
Quote endpoint. Prices a takeoff, assembles it with project metadata, renders the
requested formats, stores them privately, and returns time-limited download links.

Like every other route, no price is ever sent to or returned by the model — pricing
is the deterministic engine, and the quote is just its rendering.
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..config import settings
from ..deps import current_user
from ..engine.models import Adjustments, Takeoff
from ..engine.pricebook import load_pricebook
from ..engine.pricing_engine import PricingEngine
from ..quote.assemble import assemble_quote
from ..quote.models import ProjectInfo
from ..quote.render_pdf import to_pdf
from ..quote.render_xlsx import to_xlsx
from ..services import gcs

router = APIRouter(prefix="/quotes", tags=["quotes"])

_CONTENT_TYPE = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}
# xlsx = internal takeoff (full breakdown); pdf = customer proposal (lump-sum).
_RENDERERS = {"xlsx": to_xlsx, "pdf": to_pdf}


class QuoteRequest(BaseModel):
    project: ProjectInfo
    takeoff: Takeoff
    adjustments: Adjustments | None = None   # estimator's per-quote price tuning
    formats: list[Literal["xlsx", "pdf"]] = ["xlsx"]


class QuoteResponse(BaseModel):
    project_id: str
    total: float
    downloads: dict[str, str]   # format -> signed download URL


@router.post("", response_model=QuoteResponse)
async def create_quote(req: QuoteRequest, user: dict = Depends(current_user)) -> QuoteResponse:
    if req.project.project_id != req.takeoff.project_id:
        raise HTTPException(status_code=400, detail="project and takeoff project_id differ")

    unsupported = [f for f in req.formats if f not in _RENDERERS]
    if unsupported:
        raise HTTPException(status_code=400, detail=f"unsupported format(s): {unsupported}")

    estimate = PricingEngine(load_pricebook(user["tenant"])).price(req.takeoff, req.adjustments)
    quote = assemble_quote(req.project, estimate)

    downloads: dict[str, str] = {}
    for fmt in req.formats:
        data = _RENDERERS[fmt](quote)
        object_path = f"{user['tenant']}/{req.project.project_id}/quote.{fmt}"
        gcs.upload_bytes(settings.quotes_bucket, object_path, data, _CONTENT_TYPE[fmt])
        downloads[fmt] = gcs.signed_download_url(settings.quotes_bucket, object_path)

    return QuoteResponse(project_id=req.project.project_id, total=estimate.total, downloads=downloads)
