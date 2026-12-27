import logging
import threading
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.data_router import router as data_router
from api.questionnaire_router import router as questionnaire_router
from api.history_router import router as history_router
from mqtt.client import MqttClientManager
from mqtt.listener import MqttDataListener
from mqtt.publisher import MqttHealthAggregatePublisher
from storage.repository import DataRepository
from services.data_service import DataService
import config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

logger = logging.getLogger(__name__)

# Funzione in cui il codice prima di yield viene eseguito all'avvio del servizio/applicazione,
# ovvero prima che FastAPI cominci ad accettare richieste;
# tutto il codice della funzione che sta dopo yield viene eseguito al termine del servizio.
@asynccontextmanager
async def lifespan(app: FastAPI):
    shutdown_event = threading.Event()

    repository = DataRepository()
    repository.initialize()

    mqtt_manager = MqttClientManager()
    publisher = MqttHealthAggregatePublisher(mqtt_manager.client)

    service = DataService(repository=repository, publisher=publisher)

    app.state.repository = repository
    app.state.service = service

    MqttDataListener(client=mqtt_manager.client, service=service)

    def _connect_and_start():
        if mqtt_manager.connect_with_retry(shutdown_event):
            mqtt_manager.start_loop()

    # Crea la connessione al broker in un thread separato
    # daemon = True vuol dire che il thread si chiude in automatico
    # quando il processo principale si chiude, senza doverlo gestire esplicitamente.
    connect_thread = threading.Thread(target=_connect_and_start, daemon=True)
    connect_thread.start()

    def _health_aggregate_scheduler():
        interval = config.HEALTH_AGGREGATE_INTERVAL_SECONDS
        mode = "DEBUG (invio a ogni intervallo)" if config.HEALTH_AGGREGATE_DEBUG else "giornaliera (un invio per giorno)"
        logger.info(
            f"Scheduler aggregazione sanitaria avviato (modalità {mode}, intervallo={interval}s, "
            f"topic={config.MQTT_TOPIC_HEALTH_AGGREGATE})"
        )
        if not config.HEALTH_AGGREGATE_DEBUG and config.AGGREGATE_TODAY_HEALTH_DATA:
            logger.warning("AGGREGATE_TODAY_HEALTH_DATA ignorato: in modalità giornaliera si invia solo il giorno precedente.")
        while not shutdown_event.wait(timeout=interval):
            try:
                service.publish_daily_health_aggregate()
            except Exception as e:
                logger.error(f"Errore nello scheduler aggregazione sanitaria: {e}")

    scheduler_thread = threading.Thread(target=_health_aggregate_scheduler, daemon=True)
    scheduler_thread.start()

    yield

    # In ordine:
    # - diciamo al thread di fermarsi;
    # - aspettiamo al max 5 sec che terminino gracefully connect e scheduler;
    # - disconnettiamo il client MQTT.
    shutdown_event.set()
    connect_thread.join(timeout=5)
    scheduler_thread.join(timeout=5)
    mqtt_manager.stop()

# Crea l'app FastAPI, gestisce CORS e registra il router
app = FastAPI(title="Data Service", lifespan=lifespan)

raw_origins ="http://localhost:3000"
allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(data_router)
app.include_router(questionnaire_router)
app.include_router(history_router)

# Include l'endpoint /health
@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok"}
