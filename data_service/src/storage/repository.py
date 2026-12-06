import datetime
import logging
import psycopg2
import psycopg2.extras
import config   # File config.py creato per le env vars
from domain.measurement import Measurement
from domain.sensor_location import SensorLocation
from domain.questionnaire import QuestionnaireSubmission

logger = logging.getLogger(__name__)

# Funzione nostra per ottenere una connessione al TimescaleDB
def _get_connection():
    return psycopg2.connect(
        host=config.TIMESCALE_HOST,
        port=config.TIMESCALE_PORT,
        user=config.TIMESCALE_USER,
        password=config.TIMESCALE_PASSWORD,
        dbname=config.TIMESCALE_DB,
    )

class DataRepository:

    # Metodo che verrà chiamato una volta nel main per creare le tabelle se non esistono già
    # Converte inoltre la tabella measurements in hypertable per sfruttare le funzionalità di TimescaleDB
    def initialize(self) -> None:
        with _get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS sensor_locations (
                        device_id   TEXT PRIMARY KEY,
                        lat         DOUBLE PRECISION,
                        lon         DOUBLE PRECISION
                    )
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS measurements (
                        time        TIMESTAMPTZ     NOT NULL,
                        device_id   TEXT            NOT NULL,
                        no2         DOUBLE PRECISION,
                        pm25        DOUBLE PRECISION,
                        o3          DOUBLE PRECISION,
                        pah         DOUBLE PRECISION,
                        temperature DOUBLE PRECISION,
                        humidity    DOUBLE PRECISION,
                        lat         DOUBLE PRECISION,
                        lon         DOUBLE PRECISION
                    )
                """)

                # Trasforma la tabella measurements in hypertable per sfruttare le funzionalità di TimescaleDB
                # Di default TimescaleDB crea un hypertable partizionando i dati usando il campo time, che è quello che ci serve
                # Di default la partizione dovrebbe essere di 7 giorni, ma possiamo cambiarla se vogliamo
                cur.execute("""
                    SELECT create_hypertable(
                        'measurements', 'time',
                        if_not_exists => TRUE
                    )
                """)

                # Questa non serve renderla hypertable, perché tanto ci serve solo per
                # controllare se l'utente ha già inviato il questionario oggi, quindi solo per il confronto dell'hash
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS questionnaire_submissions (
                        time        TIMESTAMPTZ NOT NULL,
                        day         DATE        NOT NULL,
                        user_hash   TEXT        NOT NULL,
                        UNIQUE (day, user_hash)
                    )
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS questionnaire_answers (
                        time        TIMESTAMPTZ NOT NULL,
                        day         DATE        NOT NULL,
                        user_hash   TEXT        NOT NULL,
                        question_id TEXT        NOT NULL,
                        score       SMALLINT    NOT NULL CHECK (score BETWEEN 1 AND 5)
                    )
                """)

                # Rendiamo hypertable la tabella delle risposte,
                # perché le queries statistiche che facciamo sono per giorno, quindi le partizioni di TimescaleDB ci aiutano
                cur.execute("""
                    SELECT create_hypertable(
                        'questionnaire_answers', 'time',
                        if_not_exists => TRUE
                    )
                """)
        logger.info("Tabelle inizializzate correttamente.")

    # upsert è un pattern in cui, se il record esiste già, lo aggiorna con lat e long
    # nuove piuttosto che dare errore, altrimenti lo inserisce
    def upsert_location(self, location: SensorLocation) -> None:
        with _get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO sensor_locations (device_id, lat, lon)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (device_id) DO UPDATE
                        SET lat = EXCLUDED.lat,
                            lon = EXCLUDED.lon
                """, (location.device_id, location.lat, location.lon))

    # Riceve la misurazione dal sensore e la salva nel db
    def save_measurement(self, measurement: Measurement) -> None:
        with _get_connection() as conn:
            with conn.cursor() as cur:

                # Legge la posizione corrente del sensore da sensor_locations usando una SELECT.
                # Se il sensore esiste, restituisce lat e long, altrimenti None.
                cur.execute(
                    "SELECT lat, lon FROM sensor_locations WHERE device_id = %s",
                    (measurement.device_id,)
                )

                # Leggiamo la riga restituita dalla query
                row = cur.fetchone()
                lat = row[0] if row else None
                lon = row[1] if row else None

                # Inserisce la misurazione nella tabella measurements, includendo lat e long se presenti
                cur.execute("""
                    INSERT INTO measurements
                        (time, device_id, no2, pm25, o3, pah, temperature, humidity, lat, lon)
                    VALUES
                        (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    measurement.time,
                    measurement.device_id,
                    measurement.no2,
                    measurement.pm25,
                    measurement.o3,
                    measurement.pah,
                    measurement.temperature,
                    measurement.humidity,
                    lat,
                    lon,
                ))

    def get_latest_measurements(self, page: int = 1, size: int = 20) -> list[dict]:
        offset = (page - 1) * size
        with _get_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("""
                    SELECT * FROM measurements
                    ORDER BY time DESC
                    LIMIT %s OFFSET %s
                """, (size, offset))
                return [dict(row) for row in cur.fetchall()]

    def get_measurements_by_device(self, device_id: str, page: int = 1, size: int = 20) -> list[dict]:
        offset = (page - 1) * size
        with _get_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("""
                    SELECT * FROM measurements
                    WHERE device_id = %s
                    ORDER BY time DESC
                    LIMIT %s OFFSET %s
                """, (device_id, size, offset))
                return [dict(row) for row in cur.fetchall()]

    def get_latest_measurement_by_device(self, device_id: str) -> dict | None:
        with _get_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("""
                    SELECT * FROM measurements
                    WHERE device_id = %s
                    ORDER BY time DESC
                    LIMIT 1
                """, (device_id,))
                row = cur.fetchone()
                return dict(row) if row else None

    def get_latest_measurement_all_devices(self) -> list[dict]:
        with _get_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("""
                    SELECT DISTINCT ON (device_id) *
                    FROM measurements
                    ORDER BY device_id, time DESC
                """)
                return [dict(row) for row in cur.fetchall()]

    def has_submitted_today(self, user_hash: str) -> bool:
        with _get_connection() as conn:
            with conn.cursor() as cur:

                # Con SELECT 1 ci interessa solo sapere se esiste almeno una riga che soddisfa la condizione, non ci interessa il contenuto della riga stessa
                # Restituisce True se esiste almeno una riga con day = CURRENT_DATE e user_hash = user_hash, altrimenti False
                cur.execute("""
                    SELECT 1 FROM questionnaire_submissions
                    WHERE day = CURRENT_DATE AND user_hash = %s
                """, (user_hash,))
                return cur.fetchone() is not None

    def save_questionnaire(self, submission: QuestionnaireSubmission) -> None:
        with _get_connection() as conn:
            with conn.cursor() as cur:

                # Inserisce una riga nella tabella questionnaire_submissions con l'hash dell'utente e la data corrente
                # Se l'utente ha già inviato il questionario oggi, la UNIQUE constraint genererà un'eccezione
                cur.execute("""
                    INSERT INTO questionnaire_submissions (time, day, user_hash)
                    VALUES (NOW(), CURRENT_DATE, %s)
                """, (submission.user_hash,))

                # execute_batch è una funzione di psycopg2 che permette di eseguire inserire più righe in un colpo solo in modo efficiente
                psycopg2.extras.execute_batch(cur, """
                    INSERT INTO questionnaire_answers (time, day, user_hash, question_id, score)
                    VALUES (NOW(), CURRENT_DATE, %s, %s, %s)
                """, [
                    (submission.user_hash, qid, score)
                    for qid, score in submission.answers.items()
                ])

    def get_today_questionnaire_stats(self) -> dict:
        with _get_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:

                # Raggruppando le righe per question_id, calcoliamo average punteggi e count per ogni gruppo di domanda
                cur.execute("""
                    SELECT question_id,
                           ROUND(AVG(score)::numeric, 2) AS avg_score,
                           COUNT(*) AS response_count
                    FROM questionnaire_answers
                    WHERE day = CURRENT_DATE
                    GROUP BY question_id
                """)
                rows = [dict(row) for row in cur.fetchall()]

                # Contiamo il numero totale di utenti distinti che hanno compilato il questionario oggi
                cur.execute("""
                    SELECT COUNT(*) AS total_submissions
                    FROM questionnaire_submissions
                    WHERE day = CURRENT_DATE
                """)
                total = cur.fetchone()["total_submissions"]

                return {
                    "date": str(datetime.date.today()),
                    "total_submissions": total,
                    "questions": rows,
                }
