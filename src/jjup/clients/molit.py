from __future__ import annotations
import datetime
import time
from dataclasses import dataclass
from xml.etree import ElementTree as ET
import httpx
from jjup.config import settings

_ENDPOINTS = {
    "sale": "https://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev",
    "jeonse": "https://apis.data.go.kr/1613000/RTMSDataSvcAptRent/getRTMSDataSvcAptRent",
}


@dataclass(frozen=True)
class MolitTrade:
    apt_name: str
    jibun: str
    exclusive_area_m2: float
    amount: int
    floor: int | None
    contract_date: datetime.date
    legal_dong_code: str
    deal_type: str


def _text(item: ET.Element, *tags: str) -> str:
    """캡처 픽스처에서 확인한 실제 태그명을 우선순위로 시도."""
    for tag in tags:
        el = item.find(tag)
        if el is not None and el.text:
            return el.text.strip()
    return ""


def parse_trades(xml: str, lawd_cd: str, deal_type: str) -> list[MolitTrade]:
    root = ET.fromstring(xml)
    out: list[MolitTrade] = []
    for item in root.iter("item"):
        # 매매: dealAmount/거래금액, 전세: deposit/보증금 (태그 확인 전까지 모두 시도)
        amount_str = _text(
            item, "dealAmount", "거래금액", "deposit", "보증금"
        ).replace(",", "")
        if not amount_str:
            continue
        # 전용면적: 누락/파싱 불가 시 0㎡ 쓰레기 레코드이므로 스킵
        try:
            area = float(_text(item, "excluUseAr", "전용면적"))
        except ValueError:
            continue
        # 계약일: 연/월/일이 모두 숫자가 아니면 스킵 (ValueError 방지)
        year = _text(item, "dealYear", "년")
        month = _text(item, "dealMonth", "월")
        day = _text(item, "dealDay", "일")
        if not (year.isdigit() and month.isdigit() and day.isdigit()):
            continue
        floor_str = _text(item, "floor", "층")
        out.append(
            MolitTrade(
                apt_name=_text(item, "aptNm", "아파트"),
                jibun=_text(item, "jibun", "지번"),
                exclusive_area_m2=area,
                amount=int(amount_str) * 10_000,  # 만원 → 원
                floor=int(floor_str) if floor_str.lstrip("-").isdigit() else None,
                contract_date=datetime.date(int(year), int(month), int(day)),
                legal_dong_code=lawd_cd,
                deal_type=deal_type,
            )
        )
    return out


def fetch_trades(lawd_cd: str, deal_ymd: str, deal_type: str) -> list[MolitTrade]:
    if deal_type not in _ENDPOINTS:
        raise ValueError(f"unknown deal_type: {deal_type}")
    url = _ENDPOINTS[deal_type]
    params = {
        "serviceKey": settings.molit_service_key,
        "LAWD_CD": lawd_cd,
        "DEAL_YMD": deal_ymd,
        "numOfRows": "1000",
        "pageNo": "1",
    }
    last_exc: Exception | None = None
    for attempt in range(3):
        try:
            r = httpx.get(url, params=params, timeout=10)
            r.raise_for_status()
            return parse_trades(r.text, lawd_cd=lawd_cd, deal_type=deal_type)
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            if attempt < 2:  # 마지막 시도 후에는 대기하지 않음
                time.sleep(2**attempt)
    raise RuntimeError(f"국토부 조회 실패: {last_exc}")
