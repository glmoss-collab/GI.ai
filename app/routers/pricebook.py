"""
Pricebook endpoint. A tenant can upload their own pricebook (PUT, idempotent
replace) and inspect the one currently driving their estimates (GET). The book is
validated before storage, so a malformed upload is rejected at the door.

Responses return a SUMMARY only — version + category/spec counts — never the
rates themselves. The numbers are the proprietary part; there is no reason to echo
them back over the wire.
"""

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel

from ..deps import current_user
from ..engine.pricebook import PricebookError, load_pricebook
from ..services import pricebook_store

router = APIRouter(prefix="/pricebook", tags=["pricebook"])


class PricebookSummary(BaseModel):
    tenant: str
    version: str
    source: str            # "uploaded" | "default"
    category_count: int
    spec_count: int


def _summary_from_dict(tenant: str, data: dict, source: str) -> PricebookSummary:
    rates = data.get("rates", {})
    return PricebookSummary(
        tenant=tenant, version=data["version"], source=source,
        category_count=len(rates),
        spec_count=sum(len(specs) for specs in rates.values()),
    )


@router.put("", response_model=PricebookSummary)
async def upload_pricebook(
    book: dict = Body(..., description="A full pricebook matching pricebook.schema.json"),
    user: dict = Depends(current_user),
) -> PricebookSummary:
    try:
        pricebook_store.put(user["tenant"], book)
    except PricebookError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _summary_from_dict(user["tenant"], book, source="uploaded")


@router.get("", response_model=PricebookSummary)
async def active_pricebook(user: dict = Depends(current_user)) -> PricebookSummary:
    tenant = user["tenant"]
    uploaded = pricebook_store.get(tenant)
    if uploaded is not None:
        return _summary_from_dict(tenant, uploaded, source="uploaded")

    pb = load_pricebook(tenant)  # GI default
    categories, specs = pb.spec_counts()
    return PricebookSummary(tenant=tenant, version=pb.version, source="default",
                            category_count=categories, spec_count=specs)
