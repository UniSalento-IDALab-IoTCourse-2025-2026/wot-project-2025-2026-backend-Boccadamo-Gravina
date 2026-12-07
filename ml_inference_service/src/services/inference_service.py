import logging
import sys
from pathlib import Path
import joblib

from domain.pspline import PSpline
from domain.daly_calculator import INPUT_TO_MODEL_KEY, predict_daly_from_model
from dto.inference_dto import (
    BatchInferenceRequestDTO,
    BatchInferenceResponseDTO,
    DalyBreakdownDTO,
    DalyPredictionItemDTO,
)

logger = logging.getLogger(__name__)


class InferenceService:
    def __init__(self, models_dir: Path):
        self._models_dir = models_dir
        self._models: dict[str, object] = {}

    def load_models(self) -> None:
        # Registra PSpline nel namespace __main__ per compatibilità con pickle salvati da script standalone
        main_mod = sys.modules.get("__main__")
        if main_mod is not None and not hasattr(main_mod, "PSpline"):
            setattr(main_mod, "PSpline", PSpline)

        loaded: dict[str, object] = {}
        for model_key in ("pm25", "no2", "ozone", "hap"):
            model_path = self._models_dir / f"{model_key}.pkl"
            if not model_path.exists():
                raise FileNotFoundError(f"Modello non trovato: {model_path}")
            loaded[model_key] = joblib.load(model_path)
            logger.info("Caricato modello %s da %s", model_key, model_path)

        self._models = loaded

    @property
    def is_ready(self) -> bool:
        return len(self._models) == 4

    def predict_batch(self, payload: BatchInferenceRequestDTO) -> BatchInferenceResponseDTO:
        if not self.is_ready:
            raise RuntimeError("Modelli di inferenza non caricati")

        results: list[DalyPredictionItemDTO] = []

        for item in payload.items:
            raw_inputs = {
                "pm25": item.pm25,
                "no2": item.no2,
                "o3": item.o3,
                "pah": item.pah,
            }

            computed_dalys: dict[str, float | None] = {}
            total = 0.0

            for api_key, value in raw_inputs.items():
                if value is None:
                    computed_dalys[api_key] = None
                    continue
                model_key = INPUT_TO_MODEL_KEY[api_key]
                model = self._models[model_key]
                daly_val = predict_daly_from_model(model, value)
                computed_dalys[api_key] = daly_val
                total += daly_val

            results.append(
                DalyPredictionItemDTO(
                    station_id=item.station_id,
                    dalys=DalyBreakdownDTO(**computed_dalys),
                    total_daly=total,
                )
            )

        return BatchInferenceResponseDTO(
            count=len(results),
            results=results,
        )