import logging
import math
import threading
from models.detector import OnlineAnomalyDetector
from storage.state_manager import JSONStateManager
from mqtt.publisher import MqttAnomalyPublisher

logger = logging.getLogger(__name__)


def _to_finite_float(value) -> float | None:
    """Valore numerico finito, oppure None (null, stringhe, bool, NaN/inf)."""
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


class AnomalyDetectionService:
    def __init__(
        self,
        detector: OnlineAnomalyDetector,
        state_manager: JSONStateManager,
        publisher: MqttAnomalyPublisher,
    ):
        self._detector = detector
        self._state_manager = state_manager
        self._publisher = publisher
        self._lock = threading.Lock()

    def evaluate_device_telemetry(self, device_id: str, timestamp: str, sensors: dict[str, float]) -> None:
        if not isinstance(sensors, dict) or not sensors:
            return

        # Un sensore guasto (null o valore non numerico) non deve bloccare gli altri:
        # viene saltato e il suo contatore EWMA resta fermo.
        valid_readings: dict[str, float] = {}
        skipped: list[str] = []
        for name, raw in sensors.items():
            value = _to_finite_float(raw)
            if value is None:
                skipped.append(name)
            else:
                valid_readings[name] = value

        if skipped:
            logger.info(f"[{device_id}] Valori assenti o non numerici ignorati: {skipped}")
        if not valid_readings:
            return

        anomalies_detected = {}
        analysis_summary = {}

        with self._lock:
            for pollutant, val in valid_readings.items():
                res = self._detector.process_reading(device_id, pollutant, val)
                analysis_summary[pollutant] = res
                if res["is_anomaly"]:
                    anomalies_detected[pollutant] = res

            # Persistenza singola per l'intero batch di sensori
            self._state_manager.save_state(self._detector.dump_state())

        logger.info(
            f"[{device_id}] Campionamento elaborato. Stato: "
            f"{ {k: v['status'] for k, v in analysis_summary.items()} }"
        )

        if anomalies_detected:
            self._publisher.publish_anomaly(device_id, timestamp, anomalies_detected)

    def reset_device_memory(self, device_id: str) -> int:
        with self._lock:
            removed = self._detector.reset_device(device_id)
            if removed > 0:
                self._state_manager.save_state(self._detector.dump_state())
                logger.info(f"[{device_id}] Memoria resettata ({removed} chiavi rimosse).")
            return removed

    def get_device_status(self, device_id: str) -> dict:
        with self._lock:
            return self._detector.get_device_status(device_id)

    def get_all_devices_status(self) -> dict[str, dict]:
        with self._lock:
            return self._detector.get_all_devices_status()

    def evaluate_health_aggregate(
        self,
        day: str,
        timestamp: str | None,
        metrics: dict[str, float],
        symptom_burden: float | None = None,
    ) -> None:
        values_to_check: dict[str, float] = {}
        burden = _to_finite_float(symptom_burden)
        if burden is not None:
            values_to_check["symptom_burden"] = burden
        for metric_name, val in (metrics if isinstance(metrics, dict) else {}).items():
            value = _to_finite_float(val)
            if value is not None:
                values_to_check[metric_name] = value

        if not values_to_check:
            return

        anomalies_detected = {}
        analysis_summary = {}

        with self._lock:
            for metric_name, val in values_to_check.items():
                res = self._detector.process_reading("health", metric_name, val)
                analysis_summary[metric_name] = res
                if res["is_anomaly"]:
                    anomalies_detected[metric_name] = res

            self._state_manager.save_state(self._detector.dump_state())

        logger.info(
            f"[health:{day}] Aggregato sanitario elaborato. Stato: "
            f"{ {k: v['status'] for k, v in analysis_summary.items()} }"
        )

        if anomalies_detected:
            self._publisher.publish_health_anomaly(day=day, timestamp=timestamp, anomalies=anomalies_detected)