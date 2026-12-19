from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..auth.deps import get_current_user, require_csrf
from ..services import requests as svc

router = APIRouter(prefix="/requests", tags=["requests"])


class CreateRequestRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    max_price_cents: int = Field(gt=0)


@router.get("")
def browse(status: str = "open"):
    return svc.browse_requests(status)


@router.get("/{request_id}")
def get_one(request_id: UUID):
    return svc.get_request(request_id)


@router.post("", dependencies=[Depends(require_csrf)])
def create(body: CreateRequestRequest, user: dict = Depends(get_current_user)):
    return svc.create_request(user["id"], body.title, body.description, body.max_price_cents)


@router.post("/{request_id}/cancel", dependencies=[Depends(require_csrf)])
def cancel(request_id: UUID, user: dict = Depends(get_current_user)):
    return svc.cancel_request(request_id, user["id"])
