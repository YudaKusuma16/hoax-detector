import os
import sys
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI
from pydantic import BaseModel
import uvicorn

# Ensure project root is in sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from src.detector_service import HoaxDetectionService
from src.models.generative_reasoner import GenerativeFactChecker

detector_service: Optional[HoaxDetectionService] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the SVM + TF-IDF pipeline once at startup to eliminate cold-start overhead."""
    global detector_service
    detector_service = HoaxDetectionService()
    yield
    detector_service = None


app = FastAPI(
    title="HoaxLens ML Microservice",
    description="Persistent FastAPI inference service for SVM + TF-IDF hoax detection.",
    version="1.0.0",
    lifespan=lifespan,
)


class AnalyzeRequest(BaseModel):
    mode: str = "text"
    url: Optional[str] = ""
    text: Optional[str] = ""
    title: Optional[str] = ""
    label: Optional[str] = "HOAX"
    confidence: Optional[float] = 95.0
    api_key: Optional[str] = None


@app.get("/health")
def health_check():
    """Verify service health and whether the model is loaded in memory."""
    global detector_service
    if detector_service is None:
        detector_service = HoaxDetectionService()
    return {
        "status": "ok",
        "model_loaded": detector_service is not None,
        "engine": "svm_tfidf",
    }


@app.post("/reload")
def reload_model():
    """Reload the joblib model from disk without restarting the FastAPI server."""
    global detector_service
    detector_service = HoaxDetectionService()
    return {"status": "reloaded"}


@app.post("/analyze")
def analyze(payload: AnalyzeRequest):
    """Handle text, URL, and Gemini explanation requests using the in-memory model."""
    global detector_service
    try:
        mode = (payload.mode or "text").strip().lower()
        api_key = payload.api_key or os.environ.get("GEMINI_API_KEY")

        if mode == "gemini":
            text = (payload.text or "").strip()
            label = payload.label or "HOAX"
            confidence = float(payload.confidence if payload.confidence is not None else 95.0)
            checker = GenerativeFactChecker(api_key=api_key)
            explanation = checker.explain(text, predicted_label=label, confidence=confidence / 100.0)
            return {"status": "success", "explanation": explanation}

        if detector_service is None:
            detector_service = HoaxDetectionService()

        if mode == "url":
            url = (payload.url or "").strip()
            if not url:
                return {"status": "error", "error_msg": "URL tidak boleh kosong."}
            return detector_service.analyze_url(url)

        if mode == "text":
            text = (payload.text or "").strip()
            title = (payload.title or "").strip()
            if not text:
                return {"status": "error", "error_msg": "Teks tidak boleh kosong."}
            return detector_service.analyze_text(text, title=title)

        return {"status": "error", "error_msg": f"Mode '{mode}' tidak dikenal."}

    except Exception as exc:
        return {"status": "error", "error_msg": f"FastAPI ML Error: {str(exc)}"}


if __name__ == "__main__":
    host = os.environ.get("ML_SERVICE_HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", os.environ.get("ML_SERVICE_PORT", 5000)))
    uvicorn.run(app, host=host, port=port)
