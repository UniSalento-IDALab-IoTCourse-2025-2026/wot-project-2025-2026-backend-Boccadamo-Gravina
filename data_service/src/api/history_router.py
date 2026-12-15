import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from security.auth import CurrentUser, require_admin
from services.data_service import DataService

router = APIRouter(prefix="/data/history", tags=["History"])


def get_service(request: Request) -> DataService:
    service: DataService | None = getattr(request.app.state, "service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service non inizializzato",
        )
    return service


@router.get("/measurements")
def get_measurements_history(
    hours: int = Query(default=24, description="Finestra temporale in ore: 24, 168, 336 o 720"),
    _user: CurrentUser = Depends(require_admin),
    service: DataService = Depends(get_service),
):
    try:
        return service.get_measurements_history(hours=hours)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))


@router.get("/questionnaire")
def get_questionnaire_history(
    date_from: datetime.date = Query(default=None),
    date_to: datetime.date = Query(default=None),
    _user: CurrentUser = Depends(require_admin),
    service: DataService = Depends(get_service),
):
    today = datetime.date.today()
    resolved_from = date_from or (today - datetime.timedelta(days=6))
    resolved_to = date_to or today
    try:
        return service.get_questionnaire_history(date_from=resolved_from, date_to=resolved_to)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
