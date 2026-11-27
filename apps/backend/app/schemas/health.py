from datetime import datetime
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    database_connected: bool
    database_status: str
    simulation_only: bool = True
    timestamp_utc: datetime
