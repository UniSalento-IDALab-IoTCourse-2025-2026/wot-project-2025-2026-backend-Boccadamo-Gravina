import os
from pathlib import Path

def _required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Manca la variabile d'ambiente: {name}")
    return value

MODELS_DIR = Path(_required_env("MODELS_DIR"))
CORS_ORIGINS = [
    origin.strip()
    for origin in _required_env("CORS_ORIGINS").split(",")
    if origin.strip()
]

OIDC_JWKS_URL = _required_env("OIDC_JWKS_URL")
OIDC_ISSUER = _required_env("OIDC_ISSUER").rstrip("/")
