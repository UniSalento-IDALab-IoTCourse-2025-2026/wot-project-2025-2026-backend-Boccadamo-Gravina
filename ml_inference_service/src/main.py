import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.inference_router import router as inference_router
from config import CORS_ORIGINS, MODELS_DIR
from services.inference_service import InferenceService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    service = InferenceService(models_dir=MODELS_DIR)
    service.load_models()
    app.state.inference_service = service
    logger.info("AI Inference Service pronto")
    yield


app = FastAPI(title="OneHealth AI Inference Service", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(inference_router)


@app.get("/health", tags=["System"])
def health_check():
    service: InferenceService | None = getattr(app.state, "inference_service", None)
    ready = bool(service and service.is_ready)
    return {"status": "ok" if ready else "degraded", "models_loaded": ready}