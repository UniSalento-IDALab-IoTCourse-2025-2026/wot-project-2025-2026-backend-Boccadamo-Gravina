import logging
import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel
from security.auth import require_admin, CurrentUser
from services.notification_service import NotificationService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/notifications", tags=["Notifications"])

class NotificationOut(BaseModel):
    id: int
    type: str
    severity: str
    title: str
    body: str
    created_at: datetime.datetime
    read: bool

class UnreadCountOut(BaseModel):
    unread_count: int

def get_service(request: Request) -> NotificationService:
    return request.app.state.service

@router.get("", response_model=list[NotificationOut])
def list_notifications(
    limit: int = Query(default=100, ge=1, le=500),
    unread_only: bool = Query(default=False),
    _user: CurrentUser = Depends(require_admin),
    service: NotificationService = Depends(get_service),
):
    return service.get_notifications(limit=limit, unread_only=unread_only)

@router.get("/unread-count", response_model=UnreadCountOut)
def unread_count(
    _user: CurrentUser = Depends(require_admin),
    service: NotificationService = Depends(get_service),
):
    return {"unread_count": service.count_unread()}

@router.patch("/{notification_id}/read", response_model=NotificationOut)
def mark_as_read(
    notification_id: int,
    _user: CurrentUser = Depends(require_admin),
    service: NotificationService = Depends(get_service),
):
    notification = service.mark_as_read(notification_id)
    if notification is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notifica non trovata")
    return notification

@router.patch("/read-all", response_model=UnreadCountOut)
def mark_all_as_read(
    _user: CurrentUser = Depends(require_admin),
    service: NotificationService = Depends(get_service),
):
    count = service.mark_all_as_read()
    return {"unread_count": count}
