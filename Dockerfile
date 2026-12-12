# Triaj Öncelik Asistanı API (Cloud Run). Yayın kılavuzu: web/YAYINLAMA.md
# Model paketi depoda YOKTUR (PhysioNet DUA). Derlemeden önce models/triage_v1_3/ klasörüne
# bundle.joblib ve model_card.json dosyalarını koyun. İmaj yalnızca sizin Google Cloud projenizde, gizli olarak saklanır.
FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt
COPY triage/ triage/
COPY app/ app/
COPY models/triage_v1_3/bundle.joblib models/triage_v1_3/model_card.json /srv/model/
ENV TRIAGE_MODEL=/srv/model REQUIRE_AUTH=1 PYTHONUNBUFFERED=1 PORT=8080
RUN useradd --create-home appuser
USER appuser
CMD exec uvicorn app.server:app --host 0.0.0.0 --port ${PORT} --workers 1 --proxy-headers
