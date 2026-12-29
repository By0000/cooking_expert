# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS frontend
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/index.html frontend/vite.config.js ./
COPY frontend/src ./src
COPY frontend/public ./public
RUN npm run build

FROM python:3.12-slim AS runtime
WORKDIR /app
ENV COOKING_PROJECT_ROOT=/app \
    COOKING_SECRETS_FILE=/app/secrets.toml \
    PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
COPY pyproject.toml ./
# Install declared runtime dependencies only; run the source tree, not an installed project.
RUN python -c "import tomllib; p=tomllib.load(open('pyproject.toml','rb')); open('/tmp/requirements.txt','w').write('\n'.join(p['project']['dependencies']))" \
    && pip install --no-cache-dir -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt
COPY src ./src
COPY config ./config
COPY --from=frontend /build/frontend/dist ./frontend/dist
COPY --from=frontend /build/frontend/public/videos ./frontend/public/videos
RUN mkdir -p /app/var/graph-demo
EXPOSE 8003
CMD ["python", "-m", "uvicorn", "apps.api.main:app", "--host", "0.0.0.0", "--port", "8003", "--workers", "1"]
