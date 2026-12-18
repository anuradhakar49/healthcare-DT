# Hospital Digital Twin Simulation Dashboard — backend image
# Serves the FastAPI app AND the static frontend from a single container.
FROM python:3.11-slim

WORKDIR /srv

# System deps kept minimal on purpose (scikit-learn/scipy wheels are used,
# no compiler needed on standard platforms).
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend ./backend
COPY frontend ./frontend

WORKDIR /srv/backend
ENV PYTHONUNBUFFERED=1
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
