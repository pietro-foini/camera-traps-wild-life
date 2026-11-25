from typing import Annotated

from fastapi import APIRouter, Depends, Response

from camera_traps.api.dependencies import get_db
from camera_traps.api.schemas import VictronReadingInput
from camera_traps.db.models import VictronReadingModel
from camera_traps.db.postgres import PostgresHandler

victron_router = APIRouter()


@victron_router.post(path="/victron", status_code=200)
def save_victron_readings(
    readings: list[VictronReadingInput],
    db: Annotated[PostgresHandler, Depends(get_db)],
):
    """Store one or more Victron telemetry readings on database"""

    for item in readings:
        record = VictronReadingModel(
            site=item.site,
            state=item.state,
            battery_v=item.battery_v,
            battery_a=item.battery_a,
            solar_w=item.solar_w,
            yield_wh=item.yield_wh,
            load_a=item.load_a,
            recorded_at=item.recorded_at,
        )
        db.add_record(record)

    return Response(status_code=200)
