FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src

EXPOSE 8002

CMD ["uvicorn", "xiaoma_bridge.interfaces.api.app:app", "--host", "0.0.0.0", "--port", "8002"]
