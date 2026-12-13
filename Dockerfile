FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir /data && chown 10001:10001 /data
COPY compose.yaml posture.py insights.py telemetry.py assistant_local.py ./
COPY infra/*.yaml ./infra/
COPY app.py index.html console.css console.js recovery.py load_test.py ./
ENV CLOUD_DB=/data/probes.db PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
EXPOSE 8787
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8787","--no-access-log"]
