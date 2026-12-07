from fastapi import APIRouter, Depends, HTTPException, Request, status

from dto.inference_dto import BatchInferenceRequestDTO, BatchInferenceResponseDTO
from security.auth import CurrentUser, current_user
from services.inference_service import InferenceService

router = APIRouter(prefix="/inference", tags=["AI Inference"])


def get_inference_service(request: Request) -> InferenceService:
    service: InferenceService | None = getattr(request.app.state, "inference_service", None)
    if service is None or not service.is_ready:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servizio di inferenza non inizializzato",
        )
    return service


@router.post("/dalys", response_model=BatchInferenceResponseDTO)
def predict_dalys_batch(
    payload: BatchInferenceRequestDTO,
    _user: CurrentUser = Depends(current_user),
    service: InferenceService = Depends(get_inference_service),
):
    try:
        return service.predict_batch(payload)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc