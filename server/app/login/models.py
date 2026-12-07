from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional

PORTRAIT_COUNT = 10  # p1..p10 are unlocked portraits in assets/imgs/index.ts


@dataclass(frozen=True)
class User:
    id: str
    name: str
    avatar: str  # Discord CDN URL, or a bundled portrait key (e.g. "p3") for dev/bots
    is_dev: bool = False
    is_bot: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def portrait_for(user_id: str) -> str:
    digest = hashlib.sha256(user_id.encode()).digest()
    return f"p{digest[0] % PORTRAIT_COUNT + 1}"


def discord_avatar_url(user_id: str, avatar_hash: Optional[str]) -> str:
    """Discord CDN URL for a user's avatar, or a bundled portrait key as fallback."""
    if not avatar_hash:
        return portrait_for(user_id)
    ext = "gif" if avatar_hash.startswith("a_") else "png"
    return f"https://cdn.discordapp.com/avatars/{user_id}/{avatar_hash}.{ext}?size=128"
