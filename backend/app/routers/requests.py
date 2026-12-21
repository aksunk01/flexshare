from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..auth.deps import get_current_user, require_csrf
from ..menu.mock_provider import get_menu_provider
from ..menu.provider import MenuProvider, MenuProviderUnavailable, RestaurantNotFound
from ..services import ordering as ordering_svc
from ..services import requests as svc

router = APIRouter(prefix="/requests", tags=["requests"])


class CreateRequestRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    max_price_cents: int = Field(gt=0)


class CartItemBody(BaseModel):
    menu_item_id: UUID
    quantity: int = Field(gt=0)
    selected_option_ids: list[UUID] = []
    special_instructions: str = ""


class CreateRequestFromCartBody(BaseModel):
    restaurant_id: UUID
    items: list[CartItemBody] = Field(min_length=1)
    buyer_offer_cents: int = Field(gt=0)
    client_total_cents: int = Field(gt=0)
    pickup_time: datetime | None = None
    instructions: str = ""
    expires_at: datetime | None = None


@router.get("")
def browse(status: str = "open"):
    return svc.browse_requests(status)


@router.get("/{request_id}")
def get_one(request_id: UUID):
    return svc.get_request(request_id)


@router.post("", dependencies=[Depends(require_csrf)])
def create(body: CreateRequestRequest, user: dict = Depends(get_current_user)):
    return svc.create_request(user["id"], body.title, body.description, body.max_price_cents)


@router.post("/from-cart", dependencies=[Depends(require_csrf)])
async def create_from_cart(
    body: CreateRequestFromCartBody,
    user: dict = Depends(get_current_user),
    provider: MenuProvider = Depends(get_menu_provider),
):
    try:
        menu = await provider.get_menu(body.restaurant_id)
    except RestaurantNotFound:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    except MenuProviderUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    return ordering_svc.create_request_from_cart(
        requester_id=user["id"],
        restaurant_id=body.restaurant_id,
        restaurant_name=menu.restaurant.name,
        menu=menu,
        cart_items=body.items,
        buyer_offer_cents=body.buyer_offer_cents,
        client_total_cents=body.client_total_cents,
        pickup_time=body.pickup_time,
        instructions=body.instructions,
        expires_at=body.expires_at,
    )


@router.post("/{request_id}/cancel", dependencies=[Depends(require_csrf)])
def cancel(request_id: UUID, user: dict = Depends(get_current_user)):
    return svc.cancel_request(request_id, user["id"])
