#shapes of the JSON bodies sent to the backend. fields default to empty so the services can give
#friendly messages ("Please fill in every field.") instead of FastAPI's technical ones

from pydantic import BaseModel


#----- accounts -----

class LoginRequest(BaseModel):
    username: str = "" #username or email
    password: str = ""


class MfaLoginRequest(BaseModel):
    mfa_token: str = "" #from the login response when "mfa_required" is true
    code: str = ""      #6-digit code from the authenticator app


class SignupRequest(BaseModel):
    username: str = ""
    email: str = ""
    password: str = ""


class MfaCodeRequest(BaseModel):
    code: str = ""


class NotificationPreferencesRequest(BaseModel):
    #only the ones that are sent get changed
    lot_full: bool | None = None
    events: bool | None = None
    rewards: bool | None = None


class ParkingPassRequest(BaseModel):
    type: str | None = None             #one of the pass types, or null to remove the pass
    expiration_date: str | None = None  #"YYYY-MM-DD"


#----- sensors -----

class SensorReading(BaseModel):
    #send EITHER available (occupancy sensors / cameras) OR entered/exited (gate counters)
    lot_id: int
    available: int | None = None
    entered: int | None = None
    exited: int | None = None
    time: str | None = None #when it was measured, ISO 8601 (default: now)


class SensorReadingsRequest(BaseModel):
    readings: list[SensorReading] = []


#----- admin -----

class LotUpdateRequest(BaseModel):
    #only the ones that are sent get changed
    total: int | None = None
    pass_type: str | None = None


class EventRequest(BaseModel):
    name: str = ""
    location: str = ""    #building or place, e.g. "Frost Arena"
    date: str = ""        #"YYYY-MM-DD"
    start_time: str = ""  #"HH:MM" 24-hour
    end_time: str = ""
    lot_ids: list[int] = []


class RewardRequest(BaseModel):
    name: str = ""
    description: str = ""
    points_required: int = 0
