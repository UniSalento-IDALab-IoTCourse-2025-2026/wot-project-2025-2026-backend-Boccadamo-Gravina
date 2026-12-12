import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel
from security.auth import CurrentUser, require_admin, require_citizen
from services.data_service import DataService

router = APIRouter(prefix="/health-questionnaire", tags=["Questionnaire"])


def get_service(request: Request) -> DataService:
    service: DataService | None = getattr(request.app.state, "service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service non inizializzato",
        )
    return service


class AnswersPayload(BaseModel):
    answers: dict[str, int]


@router.get("")
def get_questionnaire(
    user: CurrentUser = Depends(require_citizen),
    service: DataService = Depends(get_service),
):
    return service.get_questionnaire(user_id=user.id)


@router.post("", status_code=status.HTTP_201_CREATED)
def submit_questionnaire(
    body: AnswersPayload,
    user: CurrentUser = Depends(require_citizen),
    service: DataService = Depends(get_service),
):
    try:
        service.submit_questionnaire(user_id=user.id, answers=body.answers)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    return {"detail": "Questionario salvato correttamente"}


@router.get("/stats")
def get_questionnaire_stats(
    date_from: datetime.date = Query(default=None),
    date_to: datetime.date = Query(default=None),
    _user: CurrentUser = Depends(require_admin),
    service: DataService = Depends(get_service),
):
    today = datetime.date.today()
    resolved_from = date_from or today
    resolved_to = date_to or today
    try:
        return service.get_questionnaire_stats(date_from=resolved_from, date_to=resolved_to)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
