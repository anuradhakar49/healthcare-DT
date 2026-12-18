# Stage 1: build the frontend
FROM node:20-slim AS frontend
WORKDIR /fe
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend .
RUN npm run build

# Stage 2: backend + static frontend in one container
FROM python:3.12-slim
WORKDIR /app

COPY requirements-deploy.txt ./
RUN pip install --no-cache-dir torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements-deploy.txt

COPY backend backend
COPY models models
COPY --from=frontend /fe/dist frontend/dist

WORKDIR /app/backend
# Render injects PORT at runtime (usually 10000)
EXPOSE 10000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
