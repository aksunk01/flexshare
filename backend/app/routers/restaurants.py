from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from ..auth.deps import get_current_user
from ..menu.mock_provider import get_menu_provider
from ..menu.provider import Menu, MenuProvider, MenuProviderUnavailable, Restaurant, RestaurantNotFound

router = APIRouter(tags=["restaurants"], dependencies=[Depends(get_current_user)])


@router.get("/restaurants", response_model=list[Restaurant])
async def list_restaurants(provider: MenuProvider = Depends(get_menu_provider)):
    try:
        return await provider.list_restaurants()
    except MenuProviderUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.get("/restaurants/{restaurant_id}", response_model=Restaurant)
async def get_restaurant(restaurant_id: UUID, provider: MenuProvider = Depends(get_menu_provider)):
    try:
        return await provider.get_restaurant(restaurant_id)
    except RestaurantNotFound:
        raise HTTPException(status_code=404, detail="Restaurant not found")


@router.get("/restaurants/{restaurant_id}/menu", response_model=Menu)
async def get_menu(restaurant_id: UUID, provider: MenuProvider = Depends(get_menu_provider)):
    try:
        return await provider.get_menu(restaurant_id)
    except RestaurantNotFound:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    except MenuProviderUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.get("/restaurants/{restaurant_id}/menu/items/{item_id}")
async def get_menu_item(restaurant_id: UUID, item_id: UUID, provider: MenuProvider = Depends(get_menu_provider)):
    try:
        menu = await provider.get_menu(restaurant_id)
    except RestaurantNotFound:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    except MenuProviderUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    for category in menu.categories:
        for item in category.items:
            if item.id == item_id:
                return item
    raise HTTPException(status_code=404, detail="Menu item not found")
