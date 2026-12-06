#where the parking lots' sensors / gate counters send live counts (FR-2: current availability).
#every request needs the X-Sensor-Key header (set FREEPARKING_SENSOR_KEY on the server)

from fastapi import APIRouter, Depends

from backend.dependencies import get_db, sensor
from backend.schemas import SensorReadingsRequest
from backend.services import availability_service

router = APIRouter(prefix="/sensors", tags=["sensors"], dependencies=[Depends(sensor)])


@router.post("/readings")
def post_readings(body: SensorReadingsRequest, db=Depends(get_db)):
    """One or more readings, e.g.
    {"readings": [{"lot_id": 1, "available": 512}, {"lot_id": 2, "entered": 3, "exited": 1}]}.
    Returns the updated lots."""
    return availability_service.record_sensor_readings(db, body.readings)
