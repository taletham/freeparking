#things routes ask FastAPI for with Depends(...): a database connection, the logged-in user, the sensor key

from fastapi import Depends, Header

from backend.errors import ForbiddenError, NotLoggedInError
from backend.services import auth_service
from backend.services.availability_service import check_sensor_key
from database.database import connect


def get_db():
    #one connection per request. services call db.commit() after they change something
    db = connect()

    try:
        yield db
    finally:
        db.close()


def get_token(authorization: str | None = Header(default=None)):
    #reads "Authorization: Bearer <token>"
    if authorization and authorization.startswith("Bearer "):
        return authorization[len("Bearer "):].strip()

    return None


def current_user(db=Depends(get_db), token=Depends(get_token)):
    #the logged-in user's database row (raises 401 if not logged in)
    return auth_service.user_for_token(db, token)


def optional_user(db=Depends(get_db), token=Depends(get_token)):
    #the logged-in user's row, or None (for things that work logged out but are better logged in)
    if not token:
        return None

    try:
        return auth_service.user_for_token(db, token)
    except NotLoggedInError:
        return None


def admin_user(user=Depends(current_user)):
    if not user["is_admin"]:
        raise ForbiddenError("Only administrators can do that.")

    return user


def sensor(x_sensor_key: str | None = Header(default=None)):
    #parking sensors / gate counters prove who they are with the X-Sensor-Key header
    check_sensor_key(x_sensor_key)
