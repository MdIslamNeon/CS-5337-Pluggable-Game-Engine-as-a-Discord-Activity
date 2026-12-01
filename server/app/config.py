from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    discord_client_id: str = field(default_factory=lambda: os.getenv("VITE_DISCORD_CLIENT_ID", ""))
    discord_client_secret: str = field(default_factory=lambda: os.getenv("DISCORD_CLIENT_SECRET", ""))
    discord_api_base: str = "https://discord.com/api"
    allow_dev_login: bool = field(default_factory=lambda: _bool("ALLOW_DEV_LOGIN"))
    host: str = field(default_factory=lambda: os.getenv("HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(os.getenv("PORT", "3001")))
    session_ttl_seconds: int = 60 * 60 * 24
    disconnect_grace_seconds: float = 30.0
    bot_delay_seconds: float = field(default_factory=lambda: float(os.getenv("BOT_DELAY_SECONDS", "1.2")))
    client_dist: Path = ROOT_DIR / "client" / "dist"
    cors_origins: List[str] = field(default_factory=lambda: ["http://localhost:5173"])


settings = Settings()
