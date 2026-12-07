from pydantic import BaseModel, Field, model_validator


class PollutantExposureInputDTO(BaseModel):
    station_id: str | None = Field(default=None, description="Identificativo opzionale di stazione/nodo")
    pm25: float | None = Field(default=None, ge=0.0, description="Concentrazione PM2.5")
    no2: float | None = Field(default=None, ge=0.0, description="Concentrazione NO2")
    o3: float | None = Field(default=None, ge=0.0, description="Concentrazione O3 (mappato su ozone.pkl)")
    pah: float | None = Field(default=None, ge=0.0, description="Concentrazione PAH (mappato su hap.pkl)")

    @model_validator(mode="after")
    def check_at_least_one_pollutant(self) -> "PollutantExposureInputDTO":
        if all(
            val is None
            for val in (self.pm25, self.no2, self.o3, self.pah)
        ):
            raise ValueError("Fornire almeno un inquinante tra pm25, no2, o3, pah")
        return self


class BatchInferenceRequestDTO(BaseModel):
    items: list[PollutantExposureInputDTO] = Field(
        ...,
        min_length=1,
        description="Lista di osservazioni/stazioni su cui calcolare i DALY",
    )


class DalyBreakdownDTO(BaseModel):
    pm25: float | None = None
    no2: float | None = None
    o3: float | None = None
    pah: float | None = None


class DalyPredictionItemDTO(BaseModel):
    station_id: str | None = None
    dalys: DalyBreakdownDTO
    total_daly: float


class BatchInferenceResponseDTO(BaseModel):
    count: int
    results: list[DalyPredictionItemDTO]