#shapes of the JSON bodies the app sends. fields default to empty so the services can give
#friendly messages ("Please fill in every field.") instead of FastAPI's technical ones

from pydantic import BaseModel


class LoginRequest(BaseModel):
    username: str = "" #username or email
    password: str = ""


class SignupRequest(BaseModel):
    username: str = ""
    email: str = ""
    password: str = ""


class NotificationPreferencesRequest(BaseModel):
    #only the ones that are sent get changed
    lot_full: bool | None = None
    events: bool | None = None
    rewards: bool | None = None


class LotUpdateRequest(BaseModel):
    #only the ones that are sent get changed
    total: int | None = None
    pass_type: str | None = None


class EventCreateRequest(BaseModel):
    name: str = ""
    date: str = ""        #"YYYY-MM-DD"
    start_time: str = ""  #"HH:MM" 24-hour
    end_time: str = ""
    lot_ids: list[int] = []


class RewardCreateRequest(BaseModel):
    name: str = ""
    description: str = ""
    points_required: int = 0
