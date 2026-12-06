from fastapi import APIRouter, Depends

from backend.dependencies import current_user, get_db, optional_user
from backend.services import lot_service

router = APIRouter(tags=["parking"])


@router.get("/lots")
def get_lots(db=Depends(get_db)):
    """Every lot with live availability. The app polls this every few seconds."""
    return lot_service.get_lots(db)


@router.get("/lots/recommended") #must come before /lots/{lot_id} routes
def get_recommended_lots(
    limit: int = 3, destination: str | None = None, db=Depends(get_db), user=Depends(optional_user)
):
    """The best lots to park in right now, best first. `destination` = a building name (closer lots
    score higher). When logged in, lots for the user's parking pass come first."""
    return lot_service.get_recommended_lots(db, limit, destination, user)


@router.get("/lots/{lot_id}/predictions")
def get_predictions(lot_id: int, hours: int = 3, db=Depends(get_db)):
    """Predicted open spaces for each of the next `hours` (1-3) hours (random forest model)."""
    return lot_service.get_predictions(db, lot_id, hours)


@router.post("/lots/{lot_id}/check-in")
def check_in(lot_id: int, db=Depends(get_db), user=Depends(current_user)):
    """'I parked here' - gives the lot's reward points (once every 2 hours)."""
    return lot_service.check_in(db, user, lot_id)


@router.get("/buildings")
def get_buildings(db=Depends(get_db)):
    """Campus buildings, for choosing where you're going."""
    return lot_service.get_buildings(db)
