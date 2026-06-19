"""
Project intake. GCs upload other people's copyrighted drawings, so uploads go
straight to private GCS via a signed URL — the API never proxies the bytes.
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..deps import current_user
from ..services import gcs

router = APIRouter(prefix="/projects", tags=["projects"])


class UploadRequest(BaseModel):
    project_id: str
    filename: str
    content_type: str = "application/pdf"


class UploadResponse(BaseModel):
    upload_url: str
    object_path: str


@router.post("", response_model=UploadResponse)
async def request_upload(req: UploadRequest, user: dict = Depends(current_user)) -> UploadResponse:
    object_path = f"{user['tenant']}/{req.project_id}/{req.filename}"
    url = gcs.signed_upload_url(object_path, req.content_type)
    return UploadResponse(upload_url=url, object_path=object_path)
