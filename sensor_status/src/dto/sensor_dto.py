from pydantic import BaseModel, Field, field_validator, model_validator
from domain.sensor import SensorState

class SensorLocationUpdateDTO(BaseModel):
    lat: float | None = Field(
        default=None,
        ge=-90.0,
        le=90.0,
        description="Latitudine WGS84 (None per rimuovere le coordinate)",
    )
    lon: float | None = Field(
        default=None,
        ge=-180.0,
        le=180.0,
        description="Longitudine WGS84 (None per rimuovere le coordinate)",
    )
    label: str | None = Field(
        default=None,
        max_length=120,
        description="Nome descrittivo della postazione (None o vuoto per rimuovere)",
    )

    @field_validator("label", mode="before")
    @classmethod
    def normalize_label(cls, v: str | None) -> str | None:
        if v is None:
            return None
        trimmed = v.strip()
        return trimmed if trimmed else None

    @model_validator(mode="after")
    def validate_coordinates_pair(self) -> "SensorLocationUpdateDTO":
        if (self.lat is None) != (self.lon is None):
            raise ValueError(
                "Latitudine e longitudine devono essere entrambe impostate oppure entrambe None."
            )
        return self

class SensorEnabledUpdateDTO(BaseModel):
    enabled: bool = Field(description="False per disabilitare il dispositivo, True per riabilitarlo")
    reason: str | None = Field(
        default=None,
        max_length=200,
        description="Motivo della disattivazione (ignorato quando si riabilita)",
    )

    @field_validator("reason", mode="before")
    @classmethod
    def normalize_reason(cls, v: str | None) -> str | None:
        if v is None:
            return None
        trimmed = v.strip()
        return trimmed if trimmed else None


class SensorLocationResponseDTO(BaseModel):
    device_id: str
    lat: float | None = None
    lon: float | None = None
    label: str | None = None
    location_updated_at: str
    mqtt_topic: str

class SensorStatusDTO(BaseModel):
    device_id: str
    status: SensorState
    last_seen: str
    updated_at: str
    label: str | None = None
    battery_level: float | None = None
    firmware_version: str | None = None
    sensors_health: dict[str, str] | None = None
    offline_reason: str | None = None
    lat: float | None = None
    lon: float | None = None
    location_updated_at: str | None = None
    enabled: bool = True
    disabled_at: str | None = None
    disabled_reason: str | None = None


class StatusSummaryDTO(BaseModel):
    total: int
    up: int
    down: int
    disabled: int = 0


class SensorsOverviewDTO(BaseModel):
    summary: StatusSummaryDTO
    sensors: list[SensorStatusDTO]


class SensorLabelsResponseDTO(BaseModel):
    labels: dict[str, str]
    # Endpoint pubblico: serve al frontend per nascondere le smartbox disabilitate
    # anche a guest e cittadini (che non vedono GET /sensors/status)
    disabled: list[str] = []