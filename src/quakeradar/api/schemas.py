from datetime import datetime

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class QuakeOut(ApiModel):
    id: str
    mag: float | None
    place: str
    time: datetime
    depth_km: float | None
    url: str | None
    lat: float
    lon: float


class AlertOut(ApiModel):
    quake_id: str
    mag: float
    place: str
    quake_time: datetime
    created_at: datetime
