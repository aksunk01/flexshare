from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..auth.deps import get_current_user, require_csrf
from ..services import messages as messages_svc
from ..services import transactions as svc

router = APIRouter(prefix="/transactions", tags=["transactions"])


class AcceptFromRequestBody(BaseModel):
    amount_cents: int | None = Field(default=None, gt=0)


class SendMessageBody(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


@router.get("")
def list_mine(user: dict = Depends(get_current_user)):
    return svc.list_for_user(user["id"])


@router.get("/{transaction_id}")
def get_one(transaction_id: UUID, user: dict = Depends(get_current_user)):
    return svc.get_transaction(transaction_id, user["id"])


@router.post("/from-listing/{listing_id}", dependencies=[Depends(require_csrf)])
def accept_listing(listing_id: UUID, user: dict = Depends(get_current_user)):
    return svc.accept_from_listing(user["id"], listing_id)


@router.post("/from-request/{request_id}", dependencies=[Depends(require_csrf)])
def accept_request(
    request_id: UUID, body: AcceptFromRequestBody, user: dict = Depends(get_current_user)
):
    return svc.accept_from_request(user["id"], request_id, body.amount_cents)


@router.post("/{transaction_id}/mark-placed", dependencies=[Depends(require_csrf)])
def mark_placed(transaction_id: UUID, user: dict = Depends(get_current_user)):
    return svc.mark_placed(transaction_id, user["id"])


@router.post("/{transaction_id}/complete", dependencies=[Depends(require_csrf)])
def complete(transaction_id: UUID, user: dict = Depends(get_current_user)):
    return svc.complete_transaction(transaction_id, user["id"])


@router.post("/{transaction_id}/cancel", dependencies=[Depends(require_csrf)])
def cancel(transaction_id: UUID, user: dict = Depends(get_current_user)):
    return svc.cancel_transaction(transaction_id, user["id"])


@router.get("/{transaction_id}/messages")
def list_messages(transaction_id: UUID, user: dict = Depends(get_current_user)):
    return messages_svc.list_messages(transaction_id, user["id"])


@router.post("/{transaction_id}/messages", dependencies=[Depends(require_csrf)])
def send_message(transaction_id: UUID, body: SendMessageBody, user: dict = Depends(get_current_user)):
    return messages_svc.send_message(transaction_id, user["id"], body.body)
