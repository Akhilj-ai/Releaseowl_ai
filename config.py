#task-23

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def load_dotenv(env_path=None):
    path = Path(env_path) if env_path else BASE_DIR / ".env"
    if not path.is_file():
        return

    with open(path, "r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


load_dotenv()


def get_db_path():
    return os.getenv("DB_PATH", "data/records.db")


def get_external_api_url():
    return os.getenv("EXTERNAL_API_URL", "https://mock-external-api.example.com/v1/records")


def get_external_api_token():
    return os.getenv("EXTERNAL_API_TOKEN", "")


def get_handoff_threshold():
    return int(os.getenv("HANDOFF_THRESHOLD", "3"))


def get_aging_days_threshold():
    return int(os.getenv("AGING_DAYS_THRESHOLD", "7"))


def get_repeated_work_threshold():
    return int(os.getenv("REPEATED_WORK_THRESHOLD", "5"))


def get_log_level():
    return os.getenv("LOG_LEVEL", "INFO").upper()


def get_settings():
    return {
        "db_path": get_db_path(),
        "external_api_url": get_external_api_url(),
        "external_api_token_configured": bool(get_external_api_token()),
        "handoff_threshold": get_handoff_threshold(),
        "aging_days_threshold": get_aging_days_threshold(),
        "repeated_work_threshold": get_repeated_work_threshold(),
        "log_level": get_log_level(),
    }
