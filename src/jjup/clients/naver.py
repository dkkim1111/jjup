from __future__ import annotations
import datetime
import time
from dataclasses import dataclass, field
import httpx
from playwright.sync_api import sync_playwright

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148"
    ),
    "Referer": "https://m.land.naver.com/",
    "Accept": "application/json",
}

# 네이버 매물 거래유형 코드 → 내부 표준값
_DEAL_MAP = {"A1": "sale", "B1": "jeonse", "매매": "sale", "전세": "jeonse"}


@dataclass(frozen=True)
class NaverAreaType:
    exclusive_area_m2: float
    supply_area_m2: float | None
    pyeong: float | None


@dataclass(frozen=True)
class NaverComplex:
    complex_no: str
    name: str
    lat: float
    lng: float
    # KNOWN GAP (live-capture phase): area_types not populated here — 평형 data comes from the 네이버 complex-detail endpoint, not yet captured. Until then, ingest creates no area_type rows from the 네이버 side, so area-filtered MCP queries (exclusive_area_m2=...) return empty.
    area_types: list[NaverAreaType] = field(default_factory=list)


@dataclass(frozen=True)
class NaverListing:
    listing_no: str
    complex_no: str
    deal_type: str
    price: int
    exclusive_area_m2: float | None
    floor: str | None
    direction: str | None
    dong: str | None
    agent: str | None
    posted_at: datetime.date | None


def _g(d: dict, *keys: str, default=None):
    for k in keys:
        if k in d and d[k] not in (None, ""):
            return d[k]
    return default


def _won(man_won_str) -> int:
    """'12억 3,000' 또는 '123000'(만원) 형태를 원 단위 정수로."""
    if isinstance(man_won_str, (int, float)):
        return int(man_won_str) * 10_000
    s = str(man_won_str).replace(",", "").replace(" ", "")
    won = 0
    if "억" in s:
        eok, _, rest = s.partition("억")
        won += int(eok) * 100_000_000
        s = rest
    # 만원 부분 정규화: 만/원 단위 문자 제거 후 정수 파싱
    s = s.replace("만", "").replace("원", "")
    if s.isdigit():
        won += int(s) * 10_000
    return won


def parse_complexes(payload: dict) -> list[NaverComplex]:
    rows = _g(payload, "complexList", "result", "list", default=[]) or []
    if not isinstance(rows, list):
        rows = []
    # KNOWN GAP (live-capture phase): area_types not populated here — 평형 data comes from the 네이버 complex-detail endpoint, not yet captured.
    out: list[NaverComplex] = []
    for r in rows:
        lat = _g(r, "latitude", "lat", "y")
        lng = _g(r, "longitude", "lng", "x")
        if lat is None or lng is None:
            continue
        out.append(
            NaverComplex(
                complex_no=str(_g(r, "complexNo", "hscpNo", "complexNumber", default="")),
                name=_g(r, "complexName", "hscpNm", "name", default=""),
                lat=float(lat),
                lng=float(lng),
            )
        )
    return out


def parse_listings(payload: dict) -> list[NaverListing]:
    rows = _g(payload, "articleList", "body", "list", default=[]) or []
    if not isinstance(rows, list):
        rows = []
    out: list[NaverListing] = []
    for r in rows:
        deal_raw = str(_g(r, "tradeTypeCode", "tradeTypeName", "tradTpCd", default=""))
        deal_type = _DEAL_MAP.get(deal_raw)
        if deal_type is None:
            continue
        out.append(
            NaverListing(
                listing_no=str(_g(r, "articleNo", "atclNo", default="")),
                complex_no=str(_g(r, "complexNo", "hscpNo", default="")),
                deal_type=deal_type,
                price=_won(_g(r, "dealOrWarrantPrc", "prc", "price", default=0)),
                exclusive_area_m2=(
                    float(_g(r, "area2", "spc2", default=0)) or None
                ),
                floor=_g(r, "floorInfo", "flrInfo"),
                direction=_g(r, "direction", "drc"),
                dong=_g(r, "buildingName", "bildNm"),
                agent=_g(r, "realtorName", "rltrNm"),
                posted_at=None,  # (등록일 not parsed yet — pending live capture)
            )
        )
    return out


def fetch_complexes_by_cortar(cortar_no: str) -> list[NaverComplex]:
    """Playwright로 단지목록 내부 API 응답을 가로채 파싱.
    cortar_no: 네이버 법정동 코드(스파이크에서 확인한 형식)."""
    captured: dict = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(extra_http_headers=_HEADERS)

        def on_resp(resp):
            if "complexes" in resp.url and "application/json" in (
                resp.headers.get("content-type") or ""
            ):
                try:
                    captured["c"] = resp.json()
                except Exception:  # noqa: BLE001
                    pass

        pg.on("response", on_resp)
        pg.goto(
            f"https://m.land.naver.com/cluster/ajax/complexList?cortarNo={cortar_no}",
            wait_until="networkidle",
            timeout=30000,
        )
        pg.wait_for_timeout(2000)
        b.close()
    return parse_complexes(captured.get("c", {}))


def fetch_listings(complex_no: str) -> list[NaverListing]:
    """매물 목록 내부 API 직접 호출(페이지네이션 포함)."""
    out: list[NaverListing] = []
    page = 1
    while True:
        url = "https://m.land.naver.com/complex/getComplexArticleList"
        params = {"hscpNo": complex_no, "tradTpCd": "A1:B1", "page": str(page)}
        for attempt in range(3):
            try:
                r = httpx.get(url, params=params, headers=_HEADERS, timeout=10)
                r.raise_for_status()
                batch = parse_listings(r.json())
                break
            except Exception:  # noqa: BLE001
                time.sleep(2**attempt)
                batch = []
        if not batch:
            break
        out.extend(batch)
        page += 1
        if page > 50:  # 안전장치
            break
        time.sleep(0.5)  # rate limit 예의
    return out
