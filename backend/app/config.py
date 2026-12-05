"""All settings come from environment variables (.env in docker-compose)."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv("DATABASE_URL", "postgresql://mts:mts_dev_pw@localhost:5432/maxtotalsec")
    mqtt_host: str = os.getenv("MQTT_HOST", "localhost")
    mqtt_port: int = int(os.getenv("MQTT_PORT", "1883"))

    # AI score bands (docs/AI_INPUT.md): 70+ red alert, 50-69 amber.
    risk_threshold: float = float(os.getenv("RISK_THRESHOLD", "70"))
    amber_threshold: float = float(os.getenv("AMBER_THRESHOLD", "50"))
    # Events of the same entity within this many minutes belong to the same incident.
    incident_window_min: int = int(os.getenv("INCIDENT_WINDOW_MIN", "15"))

    training_data: str = os.getenv("AI_TRAINING_DATA", "data/events.json")


settings = Settings()


@dataclass(frozen=True)
class AuthSettings:
    jwt_secret: str = os.getenv("JWT_SECRET", "change-me-for-demo")
    token_hours: int = int(os.getenv("TOKEN_HOURS", "12"))


auth_settings = AuthSettings()
