from fastapi import APIRouter, Depends

from backend.dependencies import current_user, get_db
from backend.schemas import NotificationPreferencesRequest
from backend.services import reward_service, user_service

router = APIRouter(prefix="/users/me", tags=["accounts"])


@router.get("")
def get_me(db=Depends(get_db), user=Depends(current_user)):
    return user_service.get_me(db, user)


@router.patch("/notification-preferences")
def update_notification_preferences(
    body: NotificationPreferencesRequest, db=Depends(get_db), user=Depends(current_user)
):
    return user_service.update_notification_preferences(db, user, body.model_dump())


@router.get("/redemptions")
def get_redemptions(db=Depends(get_db), user=Depends(current_user)):
    """Rewards this user has redeemed, newest first."""
    return reward_service.get_redemptions(db, user)
