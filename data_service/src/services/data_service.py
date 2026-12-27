import hashlib
import datetime
import logging
from domain.measurement import Measurement
from domain.sensor_location import SensorLocation
from domain.questionnaire import QuestionnaireSubmission, QUESTIONS, QUESTION_IDS
from storage.repository import DataRepository
from mqtt.publisher import MqttHealthAggregatePublisher
import config

logger = logging.getLogger(__name__)

# Dependency injection del repository (che viene creato nel main e passatodentro DataService))
# come parametro al costruttore della classe DataService.
# Così DataService si limita a usare i metodi di quel repository indipendentemente
# dal codice di implementazione del repository stesso, che può cambiare senza che DataService ne risenta.
class DataService:
    def __init__(
        self,
        repository: DataRepository,
        publisher: MqttHealthAggregatePublisher | None = None,
    ):
        self._repository = repository
        self._publisher = publisher

    def handle_telemetry(self, payload: dict) -> None:
        device_id = payload.get("device_id", "unknown_device")
        timestamp = payload.get("timestamp")
        sensors = payload.get("sensors", {})

        measurement = Measurement(
            time=timestamp,
            device_id=device_id,
            no2=sensors.get("no2"),
            pm25=sensors.get("pm25"),
            o3=sensors.get("o3"),
            pah=sensors.get("pah"),
            temperature=sensors.get("temperature"),
            humidity=sensors.get("humidity"),
        )

        self._repository.save_measurement(measurement)
        logger.info(f"[{device_id}] Misurazione salvata (time={timestamp})")

    def handle_location(self, payload: dict) -> None:
        device_id = payload.get("device_id", "unknown_device")
        lat = payload.get("lat")
        lon = payload.get("lon")

        location = SensorLocation(
            device_id=device_id,
            lat=lat,
            lon=lon,
        )

        self._repository.upsert_location(location)
        logger.info(f"[{device_id}] Posizione aggiornata (lat={lat}, lon={lon})")

    def _make_user_hash(self, user_id: str) -> str:
        today = datetime.date.today().isoformat()
        raw = f"{user_id}:{today}"
        return hashlib.sha256(raw.encode()).hexdigest()

    # Controlla se l'utente ha già inviato il questionario oggi, e restituisce le domande del questionario
    # Si può usare nel frontend per bloccare il form prima ancora di tentare l'invio
    def get_questionnaire(self, user_id: str) -> dict:
        user_hash = self._make_user_hash(user_id)
        already_submitted = self._repository.has_submitted_today(user_hash)
        return {
            "already_submitted": already_submitted,
            "questions": QUESTIONS,
        }

    # Fa alcuna verifiche prima di mandare i dati altrimenti raisea errore
    def submit_questionnaire(self, user_id: str, answers: dict[str, int]) -> None:
        unknown = set(answers.keys()) - QUESTION_IDS
        if unknown:
            raise ValueError(f"Domande non valide: {unknown}")

        missing = QUESTION_IDS - set(answers.keys())
        if missing:
            raise ValueError(f"Domande mancanti: {missing}")

        for qid, score in answers.items():
            if not (1 <= score <= 5):
                raise ValueError(f"Punteggio non valido per '{qid}': {score}. Deve essere tra 1 e 5.")

        user_hash = self._make_user_hash(user_id)

        if self._repository.has_submitted_today(user_hash):
            raise PermissionError("Hai già compilato il questionario oggi.")

        submission = QuestionnaireSubmission(user_hash=user_hash, answers=answers)
        self._repository.save_questionnaire(submission)
        logger.info(f"Questionario salvato (user_hash={user_hash[:8]}…)")

    # Validazione dei parametri prima di chiamare il repository per ottenere i dati storici
    def get_measurements_history(self, hours: int) -> list[dict]:
        allowed = {24, 168, 336, 720}
        if hours not in allowed:
            raise ValueError(f"Valore hours non valido: {hours}. Valori ammessi: {allowed}")
        return self._repository.get_measurements_history(hours=hours)

    def get_questionnaire_history(self, date_from: datetime.date, date_to: datetime.date) -> list[dict]:
        if date_from > date_to:
            raise ValueError("date_from non può essere successiva a date_to.")
        return self._repository.get_questionnaire_history(date_from=date_from, date_to=date_to)

    def get_questionnaire_stats(self, date_from: datetime.date, date_to: datetime.date) -> dict:
        if date_from > date_to:
            raise ValueError("date_from non può essere successiva a date_to.")
        return self._repository.get_questionnaire_stats(date_from=date_from, date_to=date_to)

    # Manda in modalità aggregata i dati sanitari DEL GIORNO PRECEDENTE.
    # In modalità normale ogni giorno viene inviato una sola volta (registro nel DB);
    # in debug a ogni chiamata, eventualmente anche il giorno in corso.
    def publish_daily_health_aggregate(self, target_day: datetime.date | None = None) -> dict | None:
        debug = bool(config.HEALTH_AGGREGATE_DEBUG)
        if target_day is None:
            offset_days = 0 if (debug and config.AGGREGATE_TODAY_HEALTH_DATA) else 1
            day = datetime.date.today() - datetime.timedelta(days=offset_days)
        else:
            day = target_day

        if not debug and self._repository.is_health_aggregate_published(day):
            return None  # già inviato: niente da fare fino al giorno dopo

        stats = self._repository.get_questionnaire_stats(date_from=day, date_to=day)
        if stats["total_submissions"] == 0:
            logger.info(f"Nessun questionario per {day}: salto pubblicazione aggregazione sanitaria.")
            if not debug:
                self._repository.mark_health_aggregate_published(day)  # giorno chiuso, non serve ricontrollarlo
            return None

        metrics = {
            row["question_id"]: float(row["avg_score"])
            for row in stats["questions"]
            if row["avg_score"] is not None
        }

        payload = {
            "day": str(day),
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "total_submissions": stats["total_submissions"],
            "symptom_burden": float(stats["symptom_burden"]) if stats["symptom_burden"] is not None else None,
            "metrics": metrics,
        }

        if self._publisher is not None:
            # Se il publish fallisce lancia un'eccezione: il giorno non viene segnato e si riprova al giro dopo
            self._publisher.publish_health_aggregate(payload)
            if not debug:
                self._repository.mark_health_aggregate_published(day)

        return payload