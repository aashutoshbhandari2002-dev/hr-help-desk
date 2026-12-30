FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY data data
COPY models models
COPY scripts/download_models.py scripts/
COPY src src
RUN useradd --create-home app && mkdir /models && chown app /models
USER app
ENV PYTHONPATH=/app/src MODEL_DIR=/models PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["uvicorn", "helpdesk.app:app", "--host", "0.0.0.0", "--port", "8000"]
