from fastapi import APIRouter, Depends

from backend.dependencies import get_db
from backend.services import event_service

router = APIRouter(prefix="/events", tags=["events"])


@router.get("")
def get_events(db=Depends(get_db)):
    """Upcoming events that affect parking, soonest first."""
    return event_service.get_upcoming_events(db)
