import json
import logging
import paho.mqtt.client as mqtt

import config

logger = logging.getLogger(__name__)


class MqttHealthAggregatePublisher:
    def __init__(self, client: mqtt.Client):
        self._client = client

    """
    Messaggio di esempio per prove debug broker MQTT
    {"day": "2026-12-17", "timestamp": "2026-12-17T21:56:05.853017+00:00", "total_submissions": 3, "symptom_burden": 4.2, "metrics": {"dry_cough": 4.2, "dyspnea": 4.2, "fatigue": 4.2, "wet_cough": 4.2, "wheezing": 4.2}}
    """
    def publish_health_aggregate(self, payload: dict) -> str:
        topic = config.MQTT_TOPIC_HEALTH_AGGREGATE
        info = self._client.publish(
            topic,
            json.dumps(payload),
            qos=1,
        )
        if info.rc == mqtt.MQTT_ERR_SUCCESS:
            logger.info(f"Aggregazione sanitaria [{payload.get('day')}] pubblicata su {topic}: {payload}")
        else:
            logger.error(f"Errore pubblicazione aggregazione sanitaria su {topic} (rc={info.rc})")
            raise RuntimeError(f"Errore pubblicazione MQTT su '{topic}' (rc={info.rc})")
        return topic