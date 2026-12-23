import json
import logging
import paho.mqtt.client as mqtt
import config
from services.notification_service import NotificationService

logger = logging.getLogger(__name__)


class MqttAnomalyListener:
    def __init__(self, client: mqtt.Client, service: NotificationService):
        self._client = client
        self._service = service
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message

    def _on_connect(self, client, userdata, flags, rc, properties=None):
        if rc == 0:
            client.subscribe(config.MQTT_TOPIC_ANOMALY, qos=1)
            client.subscribe(config.MQTT_TOPIC_HEALTH_ANOMALY, qos=1)
            logger.info(
                f"Connesso a MQTT. Subscribing a: "
                f"{config.MQTT_TOPIC_ANOMALY}, {config.MQTT_TOPIC_HEALTH_ANOMALY}"
            )
        else:
            logger.error(f"Connessione MQTT fallita con codice {rc}")

    def _on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8"))

            if msg.topic == config.MQTT_TOPIC_ANOMALY:
                self._service.handle_air_quality_anomaly(payload)
            elif msg.topic == config.MQTT_TOPIC_HEALTH_ANOMALY:
                self._service.handle_health_anomaly(payload)
            else:
                logger.warning(f"Messaggio ricevuto su topic inatteso: {msg.topic}")

        except Exception as e:
            logger.error(f"Errore durante la gestione del messaggio su {msg.topic}: {e}")
