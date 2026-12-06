from fastapi import APIRouter, Depends

from backend.dependencies import admin_user, get_db
from backend.schemas import EventRequest, LotUpdateRequest, RewardRequest
from backend.services import admin_service, prediction_service

#every route here requires an administrator (403 otherwise)
router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin_user)])


@router.patch("/lots/{lot_id}")
def update_lot(lot_id: int, body: LotUpdateRequest, db=Depends(get_db)):
    """Change a lot's total spaces and/or required pass type."""
    return admin_service.update_lot(db, lot_id, total=body.total, pass_type=body.pass_type)


#----- events -----

@router.post("/events")
def add_event(body: EventRequest, db=Depends(get_db)):
    """Adds an event (and notifies users who want event alerts)."""
    return admin_service.add_event(db, body.name, body.location, body.date, body.start_time, body.end_time, body.lot_ids)


@router.put("/events/{event_id}")
def update_event(event_id: int, body: EventRequest, db=Depends(get_db)):
    return admin_service.update_event(
        db, event_id, body.name, body.location, body.date, body.start_time, body.end_time, body.lot_ids
    )


@router.delete("/events/{event_id}")
def delete_event(event_id: int, db=Depends(get_db)):
    return admin_service.delete_event(db, event_id)


#----- rewards -----

@router.post("/rewards")
def add_reward(body: RewardRequest, db=Depends(get_db)):
    """Adds a reward (and notifies users who want reward alerts)."""
    return admin_service.add_reward(db, body.name, body.description, body.points_required)


@router.put("/rewards/{reward_id}")
def update_reward(reward_id: int, body: RewardRequest, db=Depends(get_db)):
    return admin_service.update_reward(db, reward_id, body.name, body.description, body.points_required)


@router.delete("/rewards/{reward_id}")
def delete_reward(reward_id: int, db=Depends(get_db)):
    return admin_service.delete_reward(db, reward_id)


#----- prediction model -----

@router.get("/model")
def get_model_status(db=Depends(get_db)):
    """How accurate the prediction model is, what it learned from, and how much real history there is."""
    return prediction_service.get_status(db)


@router.post("/model/retrain")
def retrain_model(db=Depends(get_db)):
    """Retrains the model on the newest history, in the background."""
    return prediction_service.retrain(db)
