from __future__ import annotations
import time
import httpx
from jjup.config import settings

_URL = "https://dapi.kakao.com/v2/local/search/address.json"


def parse_coord(payload: dict) -> tuple[float, float] | None:
    docs = payload.get("documents") or []
    if not docs:
        return None
    d = docs[0]
    return (float(d["y"]), float(d["x"]))  # (lat, lng)


def geocode(address: str) -> tuple[float, float] | None:
    headers = {"Authorization": f"KakaoAK {settings.kakao_rest_key}"}
    for attempt in range(3):
        try:
            r = httpx.get(_URL, params={"query": address}, headers=headers, timeout=10)
            r.raise_for_status()
            return parse_coord(r.json())
        except Exception:  # noqa: BLE001
            time.sleep(2**attempt)
    return None
