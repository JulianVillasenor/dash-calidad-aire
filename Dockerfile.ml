FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements-ml.txt .
RUN pip install --no-cache-dir -r requirements-ml.txt

COPY ml_features.py train_model.py model_api.py ./

EXPOSE 8000
CMD ["uvicorn", "model_api:app", "--host", "0.0.0.0", "--port", "8000"]
