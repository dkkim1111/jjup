"""Unit tests for jjup.clients.naver.

Deterministic tests use inline synthetic dicts (no network, no fixtures).
Fixture-based tests are skipped pending live 네이버 capture.
"""
from __future__ import annotations

import pytest

from jjup.clients.naver import (
    NaverComplex,
    NaverAreaType,
    NaverListing,
    _won,
    parse_complexes,
    parse_listings,
)


# ---------------------------------------------------------------------------
# _won — 만원 문자열 → 원 단위 정수
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw, expected", [
    ("12억 3,000", 1_230_000_000),
    ("5억", 500_000_000),
    ("3,000", 30_000_000),
    (50000, 500_000_000),          # int 만원 입력
    (50000.0, 500_000_000),        # float 만원 입력
    ("1억", 100_000_000),
    ("10억 5,000", 1_050_000_000),
    ("0", 0),
    # 만 suffix handling — must not drop the man-won remainder.
    # 3000만 = 3000 * 10,000 = 30,000,000원 (= 0.3억), so 12억 3000만 = 1.23억... = 1_230_000_000.
    # (Coordinator's brief listed 1_500_000_000 here, but that is arithmetically
    #  inconsistent with its own "3000만"->30_000_000 case; the correct value is 1_230_000_000.)
    ("12억 3000만", 1_230_000_000),
    ("3000만", 30_000_000),
    ("12억", 1_200_000_000),
])
def test_won(raw, expected):
    assert _won(raw) == expected


# ---------------------------------------------------------------------------
# parse_complexes
# ---------------------------------------------------------------------------

def test_parse_complexes_basic():
    payload = {
        "complexList": [
            {
                "complexNo": "123",
                "complexName": "래미안",
                "latitude": 37.5,
                "longitude": 127.05,
            }
        ]
    }
    result = parse_complexes(payload)
    assert len(result) == 1
    c = result[0]
    assert isinstance(c, NaverComplex)
    assert c.complex_no == "123"
    assert c.name == "래미안"
    assert abs(c.lat - 37.5) < 1e-6
    assert abs(c.lng - 127.05) < 1e-6


def test_parse_complexes_skips_missing_lat_lng():
    """Rows missing lat or lng must be skipped."""
    payload = {
        "complexList": [
            {"complexNo": "1", "complexName": "노위치", "latitude": 37.5},  # no lng
            {"complexNo": "2", "complexName": "노경도", "longitude": 127.0},  # no lat
            {"complexNo": "3", "complexName": "완전", "latitude": 37.6, "longitude": 127.1},
        ]
    }
    result = parse_complexes(payload)
    assert len(result) == 1
    assert result[0].complex_no == "3"


def test_parse_complexes_empty_list():
    assert parse_complexes({}) == []
    assert parse_complexes({"complexList": []}) == []


def test_parse_complexes_dict_rows_returns_empty():
    """If rows resolves to a dict (not a list), return [] cleanly — no garbage."""
    assert parse_complexes({"complexList": {"some": "dict"}}) == []


def test_parse_complexes_alt_keys():
    """_g() should fall back to alternative key names."""
    payload = {
        "complexList": [
            {"hscpNo": "999", "hscpNm": "힐스테이트", "lat": 37.4, "lng": 127.2}
        ]
    }
    result = parse_complexes(payload)
    assert len(result) == 1
    assert result[0].complex_no == "999"
    assert result[0].name == "힐스테이트"


# ---------------------------------------------------------------------------
# parse_listings
# ---------------------------------------------------------------------------

def test_parse_listings_sale():
    payload = {
        "articleList": [
            {
                "articleNo": "A1",
                "complexNo": "123",
                "tradeTypeName": "매매",
                "dealOrWarrantPrc": "12억 3,000",
                "area2": "84.97",
                "floorInfo": "5/15",
            }
        ]
    }
    result = parse_listings(payload)
    assert len(result) == 1
    l = result[0]
    assert isinstance(l, NaverListing)
    assert l.listing_no == "A1"
    assert l.complex_no == "123"
    assert l.deal_type == "sale"
    assert l.price == 1_230_000_000
    assert abs(l.exclusive_area_m2 - 84.97) < 1e-3
    assert l.floor == "5/15"


def test_parse_listings_jeonse():
    payload = {
        "articleList": [
            {
                "articleNo": "B2",
                "complexNo": "456",
                "tradeTypeName": "전세",
                "dealOrWarrantPrc": "5억",
                "area2": "59.5",
                "floorInfo": "3/10",
            }
        ]
    }
    result = parse_listings(payload)
    assert len(result) == 1
    assert result[0].deal_type == "jeonse"
    assert result[0].price == 500_000_000


def test_parse_listings_unmapped_trade_type_skipped():
    """Rows with unknown trade types must be skipped."""
    payload = {
        "articleList": [
            {
                "articleNo": "C3",
                "complexNo": "789",
                "tradeTypeName": "월세",   # not in _DEAL_MAP
                "dealOrWarrantPrc": "1억",
                "area2": "33.0",
            }
        ]
    }
    result = parse_listings(payload)
    assert result == []


def test_parse_listings_trade_code_keys():
    """tradeTypeCode key (A1/B1 codes) should also be mapped."""
    payload = {
        "articleList": [
            {
                "articleNo": "D4",
                "complexNo": "111",
                "tradeTypeCode": "A1",
                "dealOrWarrantPrc": "3,000",
                "area2": "49.0",
            }
        ]
    }
    result = parse_listings(payload)
    assert len(result) == 1
    assert result[0].deal_type == "sale"
    assert result[0].price == 30_000_000


def test_parse_listings_empty():
    assert parse_listings({}) == []
    assert parse_listings({"articleList": []}) == []


def test_parse_listings_dict_rows_returns_empty():
    """If rows resolves to a dict (not a list), return [] cleanly — no garbage."""
    assert parse_listings({"articleList": {"some": "dict"}}) == []


def test_parse_listings_zero_area_becomes_none():
    """area2 == 0 should produce exclusive_area_m2 = None (falsy float → None)."""
    payload = {
        "articleList": [
            {
                "articleNo": "E5",
                "complexNo": "222",
                "tradeTypeName": "매매",
                "dealOrWarrantPrc": "2억",
                "area2": "0",
            }
        ]
    }
    result = parse_listings(payload)
    assert len(result) == 1
    assert result[0].exclusive_area_m2 is None


# ---------------------------------------------------------------------------
# Skipped tests — pending live 네이버 fixture capture
# ---------------------------------------------------------------------------

@pytest.mark.skip(reason="needs real captured fixture — pending live 네이버 capture")
def test_parse_complexes_from_fixture():
    """Reads tests/fixtures/naver_complex_sample.json captured from live API."""
    import json
    from pathlib import Path

    fix = Path(__file__).parent / "fixtures" / "naver_complex_sample.json"
    payload = json.loads(fix.read_text(encoding="utf-8"))
    result = parse_complexes(payload)
    assert len(result) > 0
    c = result[0]
    assert c.complex_no
    assert c.name
    assert 37.0 < c.lat < 38.0
    assert 126.5 < c.lng < 127.5


@pytest.mark.skip(reason="needs real captured fixture — pending live 네이버 capture")
def test_parse_listings_from_fixture():
    """Reads tests/fixtures/naver_articles_sample.json captured from live API."""
    import json
    from pathlib import Path

    fix = Path(__file__).parent / "fixtures" / "naver_articles_sample.json"
    payload = json.loads(fix.read_text(encoding="utf-8"))
    result = parse_listings(payload)
    assert len(result) > 0
    assert result[0].deal_type in ("sale", "jeonse")
    assert result[0].price > 0
