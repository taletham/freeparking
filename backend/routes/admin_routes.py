from fastapi import APIRouter, Depends

from backend.dependencies import admin_user, get_db
from backend.schemas import EventCreateRequest, LotUpdateRequest, RewardCreateRequest
from backend.services import admin_service

#every route here requires an administrator (403 otherwise)
router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin_user)])


@router.patch("/lots/{lot_id}")
def update_lot(lot_id: int, body: LotUpdateRequest, db=Depends(get_db)):
    """Change a lot's total spaces and/or required pass type."""
    return admin_service.update_lot(db, lot_id, total=body.total, pass_type=body.pass_type)


@router.post("/events")
def add_event(body: EventCreateRequest, db=Depends(get_db)):
    return admin_service.add_event(db, body.name, body.date, body.start_time, body.end_time, body.lot_ids)


@router.post("/rewards")
def add_reward(body: RewardCreateRequest, db=Depends(get_db)):
    return admin_service.add_reward(db, body.name, body.description, body.points_required)
