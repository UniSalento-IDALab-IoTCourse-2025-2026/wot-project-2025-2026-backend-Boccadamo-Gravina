from dataclasses import dataclass


QUESTIONS = [
    {"id": "dry_cough", "text": "Hai avuto tosse secca nelle ultime 24 ore?"},
    {"id": "wet_cough", "text": "Hai avuto tosse grassa nelle ultime 24 ore?"},
    {"id": "wheezing",  "text": "Hai avvertito wheezing nelle ultime 24 ore? (fischio o sibili durante la respirazione)"},
    {"id": "fatigue",   "text": "Hai avvertito affaticamento nelle ultime 24 ore?"},
    {"id": "dyspnea",   "text": "Hai avuto dispnea nelle ultime 24 ore? (difficoltà o fatica nel respirare)"},
]

QUESTION_IDS = {q["id"] for q in QUESTIONS}


@dataclass
class QuestionnaireSubmission:
    user_hash: str
    answers: dict[str, int]
