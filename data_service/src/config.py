import os

def _required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Manca la variabile d'ambiente: {name}")
    return value

# Prendo le env vars e le faccio diventare costanti

MQTT_BROKER = _required_env("MQTT_BROKER")
MQTT_PORT = int(_required_env("MQTT_PORT"))
MQTT_USERNAME = _required_env("MQTT_USERNAME")
MQTT_PASSWORD = _required_env("MQTT_PASSWORD")
MQTT_CLIENT_ID = _required_env("MQTT_CLIENT_ID")
MQTT_TOPIC_TELEMETRY = _required_env("MQTT_TOPIC_TELEMETRY")
MQTT_TOPIC_LOCATION = _required_env("MQTT_TOPIC_LOCATION")
MQTT_TOPIC_HEALTH_AGGREGATE = _required_env("MQTT_TOPIC_HEALTH_AGGREGATE")

TIMESCALE_HOST = _required_env("TIMESCALE_HOST")
TIMESCALE_PORT = int(_required_env("TIMESCALE_PORT"))
TIMESCALE_USER = _required_env("TIMESCALE_USER")
TIMESCALE_PASSWORD = _required_env("TIMESCALE_PASSWORD")
TIMESCALE_DB = _required_env("TIMESCALE_DB")

OIDC_JWKS_URL = _required_env("OIDC_JWKS_URL")
OIDC_ISSUER = _required_env("OIDC_ISSUER").rstrip("/")
OIDC_AUDIENCE = _required_env("OIDC_AUDIENCE")

# Aggregato sanitario giornaliero:
# - HEALTH_AGGREGATE_DEBUG=0 (normale): ogni HEALTH_AGGREGATE_INTERVAL_SECONDS si controlla se il giorno
#   precedente è già stato inviato e, se no, lo si invia una volta sola (registrato nel DB, vale anche dopo un riavvio).
#   L'intervallo è solo la frequenza del controllo: conviene breve (es. 600 s) così l'invio arriva poco dopo mezzanotte.
# - HEALTH_AGGREGATE_DEBUG=1: invia a ogni intervallo senza controlli; con AGGREGATE_TODAY_HEALTH_DATA=1
#   invia il giorno in corso invece del precedente. Comodo per i test, ma l'EWMA sanitaria riceve lo stesso giorno più volte.
HEALTH_AGGREGATE_INTERVAL_SECONDS = int(_required_env("HEALTH_AGGREGATE_INTERVAL_SECONDS"))
HEALTH_AGGREGATE_DEBUG = int(_required_env("HEALTH_AGGREGATE_DEBUG"))
AGGREGATE_TODAY_HEALTH_DATA = int(_required_env("AGGREGATE_TODAY_HEALTH_DATA"))
