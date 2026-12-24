FROM node:24-bookworm-slim AS frontend
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /build
COPY web/package*.json ./
RUN npm ci --no-fund --no-audit
COPY web/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv/twiggy
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home twiggy && chown twiggy /srv/twiggy
COPY --chown=twiggy app ./app
COPY data ./data
COPY tests ./tests
COPY evaluate.py .
COPY --from=frontend /build/out ./web/out
USER twiggy
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
