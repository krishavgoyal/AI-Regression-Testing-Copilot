FROM mcr.microsoft.com/playwright/python:v1.45.1-jammy

WORKDIR /app
COPY services/api/requirements.txt ./services/api/requirements.txt
RUN pip install --no-cache-dir -r ./services/api/requirements.txt

COPY services/api/app ./services/api/app
COPY services/worker ./services/worker

WORKDIR /app/services/api
ENV PYTHONPATH=/app/services/api
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
