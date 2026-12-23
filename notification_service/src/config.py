import os


def _required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Manca la variabile d'ambiente: {name}")
    return value


def _optional_env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


MQTT_BROKER = _required_env("MQTT_BROKER")
MQTT_PORT = int(_required_env("MQTT_PORT"))
MQTT_USERNAME = _optional_env("MQTT_USERNAME")
MQTT_PASSWORD = _optional_env("MQTT_PASSWORD")
MQTT_CLIENT_ID = _required_env("MQTT_CLIENT_ID")
MQTT_TOPIC_ANOMALY = _required_env("MQTT_TOPIC_ANOMALY")
MQTT_TOPIC_HEALTH_ANOMALY = _required_env("MQTT_TOPIC_HEALTH_ANOMALY")

DB_HOST = _required_env("DB_HOST")
DB_PORT = int(_required_env("DB_PORT"))
DB_USER = _required_env("DB_USER")
DB_PASSWORD = _required_env("DB_PASSWORD")
DB_NAME = _required_env("DB_NAME")

OIDC_JWKS_URL = _required_env("OIDC_JWKS_URL")
OIDC_ISSUER = _required_env("OIDC_ISSUER").rstrip("/")
OIDC_AUDIENCE = _required_env("OIDC_AUDIENCE")

KEYCLOAK_BASE_URL = _required_env("KEYCLOAK_BASE_URL").rstrip("/")
KEYCLOAK_REALM = _required_env("KEYCLOAK_REALM")
KEYCLOAK_ADMIN_CLIENT_ID = _required_env("KEYCLOAK_ADMIN_CLIENT_ID")
KEYCLOAK_ADMIN_CLIENT_SECRET = _optional_env("KEYCLOAK_ADMIN_CLIENT_SECRET")

SMTP_HOST = _required_env("SMTP_HOST")
SMTP_PORT = int(_required_env("SMTP_PORT"))
SMTP_USER = _required_env("SMTP_USER")
SMTP_PASSWORD = _required_env("SMTP_PASSWORD")
SMTP_FROM = _required_env("SMTP_FROM")
