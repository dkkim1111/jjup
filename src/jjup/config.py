from __future__ import annotations
import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    database_url: str
    kakao_rest_key: str
    molit_service_key: str


def _require(name: str) -> str:
    val = os.environ.get(name, "")
    if not val:
        raise RuntimeError(f"환경변수 {name} 가 필요합니다 (.env 확인)")
    return val


settings = Settings(
    database_url=os.environ.get(
        "DATABASE_URL", "postgresql://jjup:jjup@localhost:5432/jjup"
    ),
    kakao_rest_key=os.environ.get("KAKAO_REST_KEY", ""),
    molit_service_key=os.environ.get("MOLIT_SERVICE_KEY", ""),
)
