import datetime
from dataclasses import dataclass

ANOMALY_TYPE = "air_quality_anomaly"
HEALTH_ANOMALY_TYPE = "health_anomaly"

SEVERITY_HIGH = "high"
SEVERITY_MEDIUM = "medium"

# Struttura notifica
@dataclass
class Notification:
    id: int
    type: str
    severity: str
    title: str
    body: str
    created_at: datetime.datetime
    read: bool
