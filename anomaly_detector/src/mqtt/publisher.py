import json
import logging
import paho.mqtt.client as mqtt

import config

logger = logging.getLogger(__name__)


class MqttAnomalyPublisher:
    def __init__(self, client: mqtt.Client):
        self._client = client

    def publish_anomaly(self, device_id: str, timestamp: str, anomalies: dict) -> None:
        anomaly_payload = {
            "device_id": device_id,
            "timestamp": timestamp,
            "anomalies": anomalies,
        }
        info = self._client.publish(
            config.TOPIC_ANOMALY,
            json.dumps(anomaly_payload),
            qos=1,
        )
        if info.rc == mqtt.MQTT_ERR_SUCCESS:
            logger.warning(f"ANOMALIA [{device_id}]! Pubblicata su {config.TOPIC_ANOMALY}: {anomaly_payload}")
        else:
            logger.error(f"Errore durante la pubblicazione dell'anomalia per [{device_id}] (rc={info.rc})")
    
    def publish_health_anomaly(self, day: str, timestamp: str | None, anomalies: dict) -> str:
        topic = config.TOPIC_HEALTH_ANOMALY
        payload = {
            "source": "health_aggregate",
            "day": day,
            "timestamp": timestamp,
            "anomalies": anomalies,
        }
        info = self._client.publish(topic, json.dumps(payload), qos=1)
        if info.rc == mqtt.MQTT_ERR_SUCCESS:
            logger.warning(f"ANOMALIA SANITARIA! Pubblicata su {topic}: {payload}")
        else:
            logger.error(f"Errore pubblicazione anomalia sanitaria per [{day}] su {topic} (rc={info.rc})")
        return topic