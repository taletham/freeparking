from fastapi import APIRouter, Depends

from backend.dependencies import current_user, get_db
from backend.schemas import MfaCodeRequest, NotificationPreferencesRequest, ParkingPassRequest
from backend.services import auth_service, notification_service, reward_service, user_service

router = APIRouter(prefix="/users/me", tags=["accounts"])


@router.get("")
def get_me(db=Depends(get_db), user=Depends(current_user)):
    return user_service.get_me(db, user)


@router.patch("/notification-preferences")
def update_notification_preferences(
    body: NotificationPreferencesRequest, db=Depends(get_db), user=Depends(current_user)
):
    return user_service.update_notification_preferences(db, user, body.model_dump())


@router.put("/parking-pass")
def set_parking_pass(body: ParkingPassRequest, db=Depends(get_db), user=Depends(current_user)):
    """Set the user's parking pass (type + expiration date), or remove it with {"type": null}."""
    return user_service.set_parking_pass(db, user, body.type, body.expiration_date)


@router.get("/redemptions")
def get_redemptions(db=Depends(get_db), user=Depends(current_user)):
    """Rewards this user has redeemed, newest first."""
    return reward_service.get_redemptions(db, user)


@router.get("/notifications")
def get_notifications(db=Depends(get_db), user=Depends(current_user)):
    """{unread, notifications: [...]}, newest first. The app polls this for the bell badge."""
    return notification_service.get_notifications(db, user)


@router.post("/notifications/read")
def mark_notifications_read(db=Depends(get_db), user=Depends(current_user)):
    return notification_service.mark_all_read(db, user)


#----- two-step login (MFA) -----

@router.post("/mfa/setup")
def start_mfa_setup(db=Depends(get_db), user=Depends(current_user)):
    """Makes a secret key to add to an authenticator app. Returns {secret, uri}. Not on until /mfa/enable."""
    return auth_service.start_mfa_setup(db, user)


@router.post("/mfa/enable")
def enable_mfa(body: MfaCodeRequest, db=Depends(get_db), user=Depends(current_user)):
    """Turns two-step login on, once the user proves their app works with a current code."""
    return auth_service.enable_mfa(db, user, body.code)


@router.post("/mfa/disable")
def disable_mfa(body: MfaCodeRequest, db=Depends(get_db), user=Depends(current_user)):
    return auth_service.disable_mfa(db, user, body.code)
