from fastapi import APIRouter, Depends

from backend.dependencies import current_user, get_db
from backend.services import lot_service

router = APIRouter(prefix="/lots", tags=["parking"])


@router.get("")
def get_lots(db=Depends(get_db)):
    """Every lot with live availability. The app polls this every few seconds."""
    return lot_service.get_lots(db)


@router.get("/recommended") #must come before /{lot_id} routes
def get_recommended_lots(limit: int = 3, db=Depends(get_db)):
    """The best lots to park in right now, best first."""
    return lot_service.get_recommended_lots(db, limit)


@router.get("/{lot_id}/predictions")
def get_predictions(lot_id: int, hours: int = 3, db=Depends(get_db)):
    """Predicted open spaces for each of the next `hours` hours (random forest model)."""
    return lot_service.get_predictions(db, lot_id, hours)


@router.post("/{lot_id}/check-in")
def check_in(lot_id: int, db=Depends(get_db), user=Depends(current_user)):
    """'I parked here' - takes a space and gives the lot's reward points."""
    return lot_service.check_in(db, user, lot_id)
