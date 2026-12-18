from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = ROOT / "models"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    sample_rate: int = 360
    window_seconds: float = 5.0
    tick_hz: float = 8.0
    default_speed: float = 12.0

    model_path: Path = MODELS_DIR / "ecg_cnn.pt"
    scaler_path: Path = MODELS_DIR / "feature_scaler.joblib"

    @property
    def window_samples(self) -> int:
        return int(self.sample_rate * self.window_seconds)

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
