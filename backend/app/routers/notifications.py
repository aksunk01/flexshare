from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from ..auth.deps import get_current_user, require_csrf
from ..services import notifications as svc

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_mine(user: dict = Depends(get_current_user)):
    return svc.list_for_user(user["id"])


@router.post("/{notification_id}/read", dependencies=[Depends(require_csrf)])
def mark_read(notification_id: UUID, user: dict = Depends(get_current_user)):
    row = svc.mark_read(user["id"], notification_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    return row
