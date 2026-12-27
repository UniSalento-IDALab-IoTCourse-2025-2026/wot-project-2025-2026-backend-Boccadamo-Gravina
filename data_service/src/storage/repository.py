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

                # Giorni il cui aggregato sanitario è già stato inviato (modalità giornaliera):
                # evita di mandare due volte lo stesso giorno, anche dopo un riavvio del servizio
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS health_aggregate_publications (
                        day          DATE PRIMARY KEY,
                        published_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                """)
        logger.info("Tabelle inizializzate correttamente.")

    def is_health_aggregate_published(self, day: datetime.date) -> bool:
        with _get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM health_aggregate_publications WHERE day = %s", (day,))
                return cur.fetchone() is not None

    def mark_health_aggregate_published(self, day: datetime.date) -> None:
        with _get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO health_aggregate_publications (day) VALUES (%s)
                    ON CONFLICT (day) DO NOTHING
                """, (day,))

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

    def get_measurements_history(self, hours: int) -> list[dict]:
        with _get_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:

                # time_bucket è una funzione di TimescaleDB che raggruppa le righe in bucket temporali.
                # In questo caso creiamo bucket da 1 ora e calcoliamo la media di ogni inquinante per bucket.
                # Il filtro NOW() - INTERVAL esclude i dati più vecchi del range richiesto.
                # Ricordiamo che qui non specifichiamo un range di date, piuttosto un numero che ci dice
                # di quante ore tornare indietro a partire da adesso con il raggruppamento per singola ora.
                cur.execute("""
                    SELECT
                        time_bucket('1 hour', time)      AS bucket,
                        ROUND(AVG(no2)::numeric,  2)     AS no2,
                        ROUND(AVG(pm25)::numeric, 2)     AS pm25,
                        ROUND(AVG(o3)::numeric,   2)     AS o3,
                        ROUND(AVG(pah)::numeric,  2)     AS pah,
                        ROUND(AVG(temperature)::numeric, 2) AS temperature,
                        ROUND(AVG(humidity)::numeric,    2) AS humidity
                    FROM measurements
                    WHERE time >= NOW() - INTERVAL '1 hour' * %s
                    GROUP BY bucket
                    ORDER BY bucket ASC
                """, (hours,))
                return [dict(row) for row in cur.fetchall()]

    def get_questionnaire_history(self, date_from: datetime.date, date_to: datetime.date) -> list[dict]:
        with _get_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:

                # Per ogni giorno del range calcoliamo la media globale (symptom_burden)
                # e la media per ciascuna delle 5 domande usando il FILTER.
                cur.execute("""
                    SELECT
                        day,
                        ROUND(AVG(score)::numeric, 2)                                        AS symptom_burden,
                        ROUND(AVG(score) FILTER (WHERE question_id = 'dry_cough')::numeric, 2)  AS dry_cough,
                        ROUND(AVG(score) FILTER (WHERE question_id = 'wet_cough')::numeric, 2)  AS wet_cough,
                        ROUND(AVG(score) FILTER (WHERE question_id = 'wheezing')::numeric,  2)  AS wheezing,
                        ROUND(AVG(score) FILTER (WHERE question_id = 'fatigue')::numeric,   2)  AS fatigue,
                        ROUND(AVG(score) FILTER (WHERE question_id = 'dyspnea')::numeric,   2)  AS dyspnea,
                        COUNT(DISTINCT user_hash)                                            AS submissions
                    FROM questionnaire_answers
                    WHERE day BETWEEN %s AND %s
                    GROUP BY day
                    ORDER BY day ASC
                """, (date_from, date_to))
                return [dict(row) for row in cur.fetchall()]

    def get_questionnaire_stats(self, date_from: datetime.date, date_to: datetime.date) -> dict:
        with _get_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:

                # Per ogni domanda: media, conteggio risposte e distribuzione punteggi 1-5
                cur.execute("""
                    SELECT
                        question_id,
                        ROUND(AVG(score)::numeric, 2)                             AS avg_score,
                        COUNT(*)                                                   AS response_count,
                        COUNT(*) FILTER (WHERE score = 1)                          AS score_1,
                        COUNT(*) FILTER (WHERE score = 2)                          AS score_2,
                        COUNT(*) FILTER (WHERE score = 3)                          AS score_3,
                        COUNT(*) FILTER (WHERE score = 4)                          AS score_4,
                        COUNT(*) FILTER (WHERE score = 5)                          AS score_5
                    FROM questionnaire_answers
                    WHERE day BETWEEN %s AND %s
                    GROUP BY question_id
                """, (date_from, date_to))
                question_rows = [dict(row) for row in cur.fetchall()]

                # Totale compilazioni nel periodo
                cur.execute("""
                    SELECT COUNT(*) AS total_submissions
                    FROM questionnaire_submissions
                    WHERE day BETWEEN %s AND %s
                """, (date_from, date_to))
                total = cur.fetchone()["total_submissions"]

                # Symptom burden: media globale su tutte le domande e tutti i giorni del periodo
                cur.execute("""
                    SELECT ROUND(AVG(score)::numeric, 2) AS symptom_burden
                    FROM questionnaire_answers
                    WHERE day BETWEEN %s AND %s
                """, (date_from, date_to))
                burden_row = cur.fetchone()
                symptom_burden = float(burden_row["symptom_burden"]) if burden_row["symptom_burden"] is not None else None

                # Domanda più sintomatica: quella con avg_score più alto nel periodo
                top = max(question_rows, key=lambda r: r["avg_score"]) if question_rows else None

                return {
                    "date_from": str(date_from),
                    "date_to": str(date_to),
                    "total_submissions": total,
                    "symptom_burden": symptom_burden,
                    "most_symptomatic_question": top["question_id"] if top else None,
                    "questions": question_rows,
                }
