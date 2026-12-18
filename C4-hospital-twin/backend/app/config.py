"""
Application-wide configuration.

Centralizes paths, default simulation parameters and constants so every
module (simulation engine, AI models, API routes) reads from one place.
"""
from pathlib import Path

# --- Paths -------------------------------------------------------------
APP_DIR = Path(__file__).resolve().parent
BACKEND_DIR = APP_DIR.parent
PROJECT_ROOT = BACKEND_DIR.parent
DATA_DIR = APP_DIR / "data"
FRONTEND_DIR = PROJECT_ROOT / "frontend"
HOSPITAL_LAYOUT_PATH = DATA_DIR / "hospital_layout.json"

# --- Simulation ----------------------------------------------------------
# 1 real second == SIM_SPEED_FACTOR simulated minutes (adjustable at runtime
# via the /api/control endpoint). Higher = faster simulated clock.
DEFAULT_SIM_SPEED_FACTOR = 60.0  # 1 real second = 1 simulated hour by default? -> tuned below
SIM_TIME_UNIT = "minutes"

# History buffer sizes (number of samples kept in memory for charts/AI)
OCCUPANCY_HISTORY_MAXLEN = 24 * 60      # enough for ~ a long session at 1 sample/min
EVENT_LOG_MAXLEN = 200

# Broadcast cadence (seconds) for the WebSocket live feed
WS_BROADCAST_INTERVAL_SECONDS = 1.0

# --- AI ------------------------------------------------------------------
FORECAST_HORIZON_HOURS_DEFAULT = 12
SYNTHETIC_HISTORY_DAYS = 45          # synthetic "past EHR data" used to pre-train the forecaster
ANOMALY_CONTAMINATION = 0.05         # expected proportion of anomalous points for IsolationForest

# --- CORS ------------------------------------------------------------------
ALLOWED_ORIGINS = ["*"]  # relaxed for a student/course project running locally
