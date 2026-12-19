from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..auth.deps import get_current_user, require_csrf
from ..services import listings as svc

router = APIRouter(prefix="/listings", tags=["listings"])


class CreateListingRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    price_cents: int = Field(gt=0)


@router.get("")
def browse(status: str = "active"):
    return svc.browse_listings(status)


@router.get("/{listing_id}")
def get_one(listing_id: UUID):
    return svc.get_listing(listing_id)


@router.post("", dependencies=[Depends(require_csrf)])
def create(body: CreateListingRequest, user: dict = Depends(get_current_user)):
    return svc.create_listing(user["id"], body.title, body.description, body.price_cents)


@router.post("/{listing_id}/cancel", dependencies=[Depends(require_csrf)])
def cancel(listing_id: UUID, user: dict = Depends(get_current_user)):
    return svc.cancel_listing(listing_id, user["id"])
