from __future__ import annotations

import os
import pathlib
from dataclasses import dataclass

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _load_dotenv() -> dict[str, str]:
    path = ROOT / ".env"
    if not path.is_file():
        return {}
    result: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        result[key.strip()] = value.strip().strip('"').strip("'")
    return result


@dataclass(frozen=True)
class Settings:
    admin_url: str
    portal_url: str
    admin_user: str
    admin_pass: str
    member_user: str
    member_pass: str
    other_member_user: str
    other_member_pass: str
    product_id: int
    sku_id: int
    address_id: int
    timeout: float


def load_settings() -> Settings:
    env = _load_dotenv()
    env.update({k: v for k, v in os.environ.items() if k.startswith("MALL_")})
    return Settings(
        admin_url=env.get("MALL_ADMIN_URL", "http://127.0.0.1:8080").rstrip("/"),
        portal_url=env.get("MALL_PORTAL_URL", "http://127.0.0.1:8085").rstrip("/"),
        admin_user=env.get("MALL_ADMIN_USER", "admin"),
        admin_pass=env.get("MALL_ADMIN_PASS", "macro123"),
        member_user=env.get("MALL_MEMBER_USER", "test"),
        member_pass=env.get("MALL_MEMBER_PASS", "123456"),
        other_member_user=env.get("MALL_OTHER_MEMBER_USER", "windy"),
        other_member_pass=env.get("MALL_OTHER_MEMBER_PASS", "123456"),
        product_id=int(env.get("MALL_PRODUCT_ID", "26")),
        sku_id=int(env.get("MALL_SKU_ID", "110")),
        address_id=int(env.get("MALL_ADDRESS_ID", "4")),
        timeout=float(env.get("MALL_TIMEOUT", "20")),
    )


SETTINGS = load_settings()

