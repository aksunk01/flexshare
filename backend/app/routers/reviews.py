from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..auth.deps import get_current_user, require_csrf
from ..services import reviews as svc

router = APIRouter(prefix="/reviews", tags=["reviews"])


class CreateReviewBody(BaseModel):
    rating: int = Field(ge=1, le=5)
    body: str = ""


@router.get("/for/{user_id}")
def list_for_user(user_id: UUID):
    return svc.list_for_user(user_id)


@router.post("/transactions/{transaction_id}", dependencies=[Depends(require_csrf)])
def create(transaction_id: UUID, body: CreateReviewBody, user: dict = Depends(get_current_user)):
    return svc.create_review(transaction_id, user["id"], body.rating, body.body)
