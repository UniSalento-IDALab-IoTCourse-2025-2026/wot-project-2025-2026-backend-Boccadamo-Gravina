import json
import logging
import threading
from datetime import datetime, timezone

from domain.sensor import SensorStatus, SensorState
from storage.sensor_repository import SensorRepository
from mqtt.publisher import MqttLocationPublisher
from dto.sensor_dto import (
    SensorStatusDTO,
    SensorsOverviewDTO,
    StatusSummaryDTO,
    SensorLocationResponseDTO,
    SensorLabelsResponseDTO,
)

logger = logging.getLogger(__name__)


class SensorService:
    def __init__(
        self,
        repository: SensorRepository,
        publisher: MqttLocationPublisher | None = None,
    ):
        self._repo = repository
        self._publisher = publisher
        self._lock = threading.Lock()

    def update_from_mqtt(self, topic_device_id: str, payload_raw: str) -> SensorStatus:
        data = json.loads(payload_raw)

        # Usa il device_id nel JSON se presente, altrimenti quello estratto dal topic
        device_id = data.get("device_id") or topic_device_id
        raw_status = str(data.get("status", "offline")).lower()
        normalized_state: SensorState = "up" if raw_status == "online" else "down"

        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        sensor_timestamp = data.get("timestamp", now_iso)

        # Recupera eventuale stato precedente per non perdere batteria/firmware/coordinate/label su LWT
        with self._lock:
            previous = self._repo.find_by_id(device_id)
            preserved_label = previous.label if previous else None
            # La disattivazione è una scelta dell'admin: un heartbeat o un LWT non la cambia
            preserved_enabled = {
                "enabled": previous.enabled if previous else True,
                "disabled_at": previous.disabled_at if previous else None,
                "disabled_reason": previous.disabled_reason if previous else None,
            }

            if normalized_state == "up":
                sensor = SensorStatus(
                    device_id=device_id,
                    status="up",
                    last_seen=sensor_timestamp,
                    updated_at=now_iso,
                    label=preserved_label,
                    battery_level=data.get("battery_level"),
                    firmware_version=data.get("firmware_version"),
                    sensors_health=data.get("sensors_health"),
                    offline_reason=None,
                    lat=previous.lat if previous else None,
                    lon=previous.lon if previous else None,
                    location_updated_at=previous.location_updated_at if previous else None,
                    **preserved_enabled,
                )
            else:
                sensor = SensorStatus(
                    device_id=device_id,
                    status="down",
                    last_seen=sensor_timestamp,
                    updated_at=now_iso,
                    label=preserved_label,
                    battery_level=previous.battery_level if previous else None,
                    firmware_version=previous.firmware_version if previous else None,
                    sensors_health=previous.sensors_health if previous else None,
                    offline_reason=data.get("reason", "unknown"),
                    lat=previous.lat if previous else None,
                    lon=previous.lon if previous else None,
                    location_updated_at=previous.location_updated_at if previous else None,
                    **preserved_enabled,
                )

            self._repo.save(sensor)
            return sensor

    def update_location(
        self,
        device_id: str,
        lat: float,
        lon: float,
        label: str | None = None,
    ) -> SensorLocationResponseDTO:
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        with self._lock:
            existing = self._repo.find_by_id(device_id)

            if existing:
                existing.lat = lat
                existing.lon = lon
                existing.label = label
                existing.location_updated_at = now_iso
                existing.updated_at = now_iso
                sensor = existing
            else:
                sensor = SensorStatus(
                    device_id=device_id,
                    status="down",
                    last_seen=now_iso,
                    updated_at=now_iso,
                    label=label,
                    offline_reason="unprovisioned",
                    lat=lat,
                    lon=lon,
                    location_updated_at=now_iso,
                )

            self._repo.save(sensor)

        topic = ""
        if self._publisher is not None:
            topic = self._publisher.publish_location(device_id, lat, lon, now_iso)

        return SensorLocationResponseDTO(
            device_id=device_id,
            lat=lat,
            lon=lon,
            label=label,
            location_updated_at=now_iso,
            mqtt_topic=topic,
        )

    def set_enabled(self, device_id: str, enabled: bool, reason: str | None = None) -> SensorStatusDTO | None:
        """Disabilita o riabilita un dispositivo già noto. None se il device_id non esiste."""
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        with self._lock:
            sensor = self._repo.find_by_id(device_id)
            if sensor is None:
                return None

            if enabled:
                sensor.enabled = True
                sensor.disabled_at = None
                sensor.disabled_reason = None
            else:
                # Se è già disabilitato conserva la data originale e aggiorna solo il motivo
                if sensor.enabled or not sensor.disabled_at:
                    sensor.disabled_at = now_iso
                sensor.enabled = False
                sensor.disabled_reason = reason
            sensor.updated_at = now_iso
            self._repo.save(sensor)

        logger.info(
            f"[{device_id}] {'Riabilitato' if enabled else 'Disabilitato'}"
            + (f" (motivo: {reason})" if not enabled and reason else "")
        )
        return self._to_dto(sensor)

    def get_labels(self) -> SensorLabelsResponseDTO:
        with self._lock:
            sensors = self._repo.find_all()

        labels: dict[str, str] = {}
        for s in sensors:
            if s.label and s.label.strip():
                labels[s.device_id] = s.label.strip()

        disabled = sorted(s.device_id for s in sensors if not s.enabled)
        return SensorLabelsResponseDTO(labels=labels, disabled=disabled)

    def get_overview(self) -> SensorsOverviewDTO:
        with self._lock:
            sensors = self._repo.find_all()
        up_count = sum(1 for s in sensors if s.status == "up")
        down_count = len(sensors) - up_count

        return SensorsOverviewDTO(
            summary=StatusSummaryDTO(
                total=len(sensors),
                up=up_count,
                down=down_count,
                disabled=sum(1 for s in sensors if not s.enabled),
            ),
            sensors=[self._to_dto(s) for s in sensors],
        )

    def get_sensor_by_id(self, device_id: str) -> SensorStatusDTO | None:
        with self._lock:
            sensor = self._repo.find_by_id(device_id)
        if not sensor:
            return None
        return self._to_dto(sensor)

    @staticmethod
    def _to_dto(sensor: SensorStatus) -> SensorStatusDTO:
        return SensorStatusDTO(
            device_id=sensor.device_id,
            status=sensor.status,
            last_seen=sensor.last_seen,
            updated_at=sensor.updated_at,
            label=sensor.label,
            battery_level=sensor.battery_level,
            firmware_version=sensor.firmware_version,
            sensors_health=sensor.sensors_health,
            offline_reason=sensor.offline_reason,
            lat=sensor.lat,
            lon=sensor.lon,
            location_updated_at=sensor.location_updated_at,
            enabled=sensor.enabled,
            disabled_at=sensor.disabled_at,
            disabled_reason=sensor.disabled_reason,
        )