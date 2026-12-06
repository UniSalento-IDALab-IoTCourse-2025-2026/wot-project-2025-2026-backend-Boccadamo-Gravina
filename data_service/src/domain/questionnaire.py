from dataclasses import dataclass


QUESTIONS = [
    {"id": "cough",      "text": "Hai avuto tosse nelle ultime 24 ore?"},
    {"id": "breathless", "text": "Hai sentito il respiro affannoso?"},
    {"id": "throat",     "text": "Hai avuto irritazione alla gola?"},
    {"id": "eyes",       "text": "Hai avuto bruciore agli occhi?"},
    {"id": "fatigue",    "text": "Hai avvertito stanchezza insolita?"},
]

QUESTION_IDS = {q["id"] for q in QUESTIONS}


@dataclass
class QuestionnaireSubmission:
    user_hash: str
    answers: dict[str, int]
