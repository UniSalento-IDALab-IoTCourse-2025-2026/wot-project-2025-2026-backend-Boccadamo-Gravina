import logging
from domain.notification import (
    Notification,
    ANOMALY_TYPE,
    HEALTH_ANOMALY_TYPE,
    SEVERITY_HIGH,
    SEVERITY_MEDIUM,
)
from storage.repository import NotificationRepository
from notifier.mailer import Mailer

logger = logging.getLogger(__name__)

class NotificationService:
    def __init__(self, repository: NotificationRepository, mailer: Mailer):
        self._repository = repository
        self._mailer = mailer

    def handle_air_quality_anomaly(self, payload: dict) -> None:
        device_id = payload.get("device_id", "sconosciuto")
        timestamp = payload.get("timestamp", "")
        anomalies: dict = payload.get("anomalies", {})

        if not anomalies:
            return

        pollutants = ", ".join(anomalies.keys())
        title = f"Anomalia rilevata su {device_id}"
        body = (
            f"Il sensore {device_id} ha rilevato valori anomali alle {timestamp}.\n"
            f"Inquinanti coinvolti: {pollutants}.\n\n"
            f"Dettagli: {anomalies}"
        )

        notification = self._repository.save(
            type=ANOMALY_TYPE,
            severity=SEVERITY_HIGH,
            title=title,
            body=body,
        )
        logger.warning(f"Notifica anomalia aria creata (id={notification.id}, device={device_id})")
        self._mailer.send(subject=title, body=body)

    def handle_health_anomaly(self, payload: dict) -> None:
        day = payload.get("day", "sconosciuto")
        anomalies: dict = payload.get("anomalies", {})

        if not anomalies:
            return

        symptoms = ", ".join(anomalies.keys())
        title = f"Anomalia sanitaria rilevata ({day})"
        body = (
            f"Sono stati rilevati valori anomali nei dati sanitari aggregati del {day}.\n"
            f"Sintomi coinvolti: {symptoms}.\n\n"
            f"Dettagli: {anomalies}"
        )

        notification = self._repository.save(
            type=HEALTH_ANOMALY_TYPE,
            severity=SEVERITY_MEDIUM,
            title=title,
            body=body,
        )
        logger.warning(f"Notifica anomalia sanitaria creata (id={notification.id}, day={day})")
        self._mailer.send(subject=title, body=body)

    def get_notifications(self, limit: int = 100, unread_only: bool = False) -> list[Notification]:
        return self._repository.get_all(limit=limit, unread_only=unread_only)

    def mark_as_read(self, notification_id: int) -> Notification | None:
        return self._repository.mark_as_read(notification_id)

    def mark_all_as_read(self) -> int:
        return self._repository.mark_all_as_read()

    def count_unread(self) -> int:
        return self._repository.count_unread()
