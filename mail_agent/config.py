"""Configuration lue dans .env (ou les variables d'environnement)."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
CACHE_DIR = ROOT / ".cache"


@dataclass(frozen=True)
class Config:
    llm_base_url: str
    llm_model: str
    ms_client_id: str
    ms_authority: str
    target_folder: str
    lookback_days: int
    max_messages: int
    min_confidence: float
    vip_senders: tuple[str, ...]


def load_config() -> Config:
    load_dotenv(ROOT / ".env")
    env = os.environ.get
    vip = tuple(
        s.strip().lower() for s in env("VIP_SENDERS", "").split(",") if s.strip()
    )
    return Config(
        llm_base_url=env("LLM_BASE_URL", "").strip().rstrip("/"),
        llm_model=env("LLM_MODEL", "gemma4:12b").strip(),
        ms_client_id=env("MS_CLIENT_ID", "").strip(),
        ms_authority=env(
            "MS_AUTHORITY", "https://login.microsoftonline.com/consumers"
        ).strip(),
        target_folder=env("TARGET_FOLDER", "Peu important").strip(),
        lookback_days=int(env("LOOKBACK_DAYS", "7")),
        max_messages=int(env("MAX_MESSAGES", "100")),
        min_confidence=float(env("MIN_CONFIDENCE", "0.75")),
        vip_senders=vip,
    )
