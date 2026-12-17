import json
import logging
import paho.mqtt.client as mqtt

import config

logger = logging.getLogger(__name__)


class MqttHealthAggregatePublisher:
    def __init__(self, client: mqtt.Client):
        self._client = client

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