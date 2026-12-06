#DEMO MODE ONLY (FREEPARKING_DEMO=1): controls the simulated traffic (Ctrl+R in the app).
#with FREEPARKING_DEMO=0 these routes aren't added at all (see backend/main.py)

from fastapi import APIRouter, Depends

from backend.dependencies import get_db
from backend.services import traffic_simulator

router = APIRouter(prefix="/demo", tags=["demo"])


@router.get("/traffic-mode")
def get_traffic_mode():
    return {"mode": traffic_simulator.current_mode()}


@router.post("/traffic-mode/next")
def next_traffic_mode(db=Depends(get_db)):
    """normal -> rush hour (lots fill up) -> leaving (lots empty) -> normal"""
    return {"mode": traffic_simulator.next_mode(db)}
