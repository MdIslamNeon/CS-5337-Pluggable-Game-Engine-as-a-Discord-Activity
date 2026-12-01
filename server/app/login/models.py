from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass
from typing import Any, Dict

PORTRAIT_COUNT = 10  # p1..p10 are unlocked portraits in assets/imgs/index.ts


@dataclass(frozen=True)
class User:
    id: str
    name: str
    avatar: str  # portrait key, e.g. "p3"
    is_dev: bool = False
    is_bot: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def portrait_for(user_id: str) -> str:
    digest = hashlib.sha256(user_id.encode()).digest()
    return f"p{digest[0] % PORTRAIT_COUNT + 1}"
