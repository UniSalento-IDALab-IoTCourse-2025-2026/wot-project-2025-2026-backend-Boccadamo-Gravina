from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from security.auth import CurrentUser, require_citizen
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


@router.get("/today")
def get_today_stats(
    _user: CurrentUser = Depends(require_citizen),
    service: DataService = Depends(get_service),
):
    return service.get_questionnaire_stats()
