import logging
import threading
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.notification_router import router as notification_router
from mqtt.client import MqttClientManager
from mqtt.listener import MqttAnomalyListener
from storage.repository import NotificationRepository
from services.notification_service import NotificationService
from notifier.mailer import Mailer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    shutdown_event = threading.Event()

    repository = NotificationRepository()
    repository.initialize()

    mailer = Mailer()
    service = NotificationService(repository=repository, mailer=mailer)

    app.state.service = service

    mqtt_manager = MqttClientManager()
    MqttAnomalyListener(client=mqtt_manager.client, service=service)

    def _connect_and_start():
        if mqtt_manager.connect_with_retry(shutdown_event):
            mqtt_manager.start_loop()

    connect_thread = threading.Thread(target=_connect_and_start, daemon=True)
    connect_thread.start()

    yield

    shutdown_event.set()
    connect_thread.join(timeout=5)
    mqtt_manager.stop()

app = FastAPI(title="Notification Service", lifespan=lifespan)

raw_origins = "http://localhost:3000"
allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(notification_router)

@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok"}
