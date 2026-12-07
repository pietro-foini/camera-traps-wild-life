from typing import Annotated

from fastapi import APIRouter, Depends, Response

from camera_traps.api.dependencies import get_db
from camera_traps.api.schemas import VictronReadingInput
from camera_traps.db.models import VictronReadingModel
from camera_traps.db.postgres import PostgresHandler

victron_router = APIRouter()


@victron_router.post(path="/victron-readings", status_code=200)
def save_victron_reading(
    item: VictronReadingInput,
    db: Annotated[PostgresHandler, Depends(get_db)],
):
    """Store a single Victron telemetry reading on database"""

    record = VictronReadingModel(
        site=item.site,
        state=item.state,
        battery_v=item.battery_v,
        battery_a=item.battery_a,
        solar_w=item.solar_w,
        yield_wh=item.yield_wh,
        load_a=item.load_a,
        temperature=item.temperature,
        recorded_at=item.recorded_at,
    )
    db.add_record(record)

    return Response(status_code=200)
