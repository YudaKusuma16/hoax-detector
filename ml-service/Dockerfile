FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ml_server.py .
COPY src/ ./src/
COPY saved_models/svm_tfidf_pipeline.joblib ./saved_models/svm_tfidf_pipeline.joblib

EXPOSE 5000

CMD ["sh", "-c", "uvicorn ml_server:app --host 0.0.0.0 --port ${PORT:-5000} --workers 1"]
