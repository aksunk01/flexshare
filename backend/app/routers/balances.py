from fastapi import APIRouter, Depends, HTTPException

from ..auth.deps import get_current_user
from ..dining.mock_provider import get_dining_provider
from ..dining.provider import DiningBalanceProvider, DiningProviderUnavailable

router = APIRouter(prefix="/me", tags=["balances"])


@router.get("/balances")
async def get_my_balances(
    user: dict = Depends(get_current_user),
    provider: DiningBalanceProvider = Depends(get_dining_provider),
):
    try:
        balances = await provider.get_balances(user["id"])
    except DiningProviderUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    return balances
