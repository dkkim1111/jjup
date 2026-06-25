from __future__ import annotations
import datetime
from pathlib import Path

import pytest

from jjup.clients.molit import parse_trades

# ---------------------------------------------------------------------------
# Synthetic XML for deterministic unit test (no network, no serviceKey needed)
# Tag names match the documented data.go.kr field names the parser reads.
# ---------------------------------------------------------------------------
_SALE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<response>
  <body>
    <items>
      <item>
        <aptNm>래미안아파트</aptNm>
        <jibun>100</jibun>
        <excluUseAr>84.99</excluUseAr>
        <dealAmount>250,000</dealAmount>
        <dealYear>2026</dealYear>
        <dealMonth>5</dealMonth>
        <dealDay>10</dealDay>
        <floor>15</floor>
      </item>
      <item>
        <aptNm>힐스테이트</aptNm>
        <jibun>200</jibun>
        <excluUseAr>59.50</excluUseAr>
        <dealAmount>180,000</dealAmount>
        <dealYear>2026</dealYear>
        <dealMonth>5</dealMonth>
        <dealDay>20</dealDay>
        <floor>-1</floor>
      </item>
    </items>
  </body>
</response>
"""

_JEONSE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<response>
  <body>
    <items>
      <item>
        <aptNm>자이아파트</aptNm>
        <jibun>300</jibun>
        <excluUseAr>75.00</excluUseAr>
        <deposit>55,000</deposit>
        <dealYear>2026</dealYear>
        <dealMonth>6</dealMonth>
        <dealDay>1</dealDay>
        <floor>7</floor>
      </item>
    </items>
  </body>
</response>
"""


class TestParseTrades:
    """Deterministic unit tests for parse_trades — no network required."""

    def test_sale_deal_type(self) -> None:
        trades = parse_trades(_SALE_XML, lawd_cd="11680", deal_type="sale")
        assert len(trades) == 2
        assert all(t.deal_type == "sale" for t in trades)

    def test_sale_amount_conversion(self) -> None:
        """'250,000' 만원 → 2_500_000_000 원."""
        trades = parse_trades(_SALE_XML, lawd_cd="11680", deal_type="sale")
        assert trades[0].amount == 2_500_000_000
        assert trades[1].amount == 1_800_000_000

    def test_sale_exclusive_area(self) -> None:
        trades = parse_trades(_SALE_XML, lawd_cd="11680", deal_type="sale")
        assert trades[0].exclusive_area_m2 == pytest.approx(84.99)
        assert trades[1].exclusive_area_m2 == pytest.approx(59.50)

    def test_sale_contract_date(self) -> None:
        trades = parse_trades(_SALE_XML, lawd_cd="11680", deal_type="sale")
        assert isinstance(trades[0].contract_date, datetime.date)
        assert trades[0].contract_date == datetime.date(2026, 5, 10)

    def test_sale_floor(self) -> None:
        trades = parse_trades(_SALE_XML, lawd_cd="11680", deal_type="sale")
        assert trades[0].floor == 15
        assert trades[1].floor == -1  # negative floor parses correctly

    def test_sale_legal_dong_code(self) -> None:
        trades = parse_trades(_SALE_XML, lawd_cd="11680", deal_type="sale")
        assert all(t.legal_dong_code == "11680" for t in trades)

    def test_sale_apt_name(self) -> None:
        trades = parse_trades(_SALE_XML, lawd_cd="11680", deal_type="sale")
        assert trades[0].apt_name == "래미안아파트"

    def test_jeonse_deal_type_and_deposit_tag(self) -> None:
        """전세 응답에서 deposit 태그를 금액으로 올바르게 읽는지 확인."""
        trades = parse_trades(_JEONSE_XML, lawd_cd="11680", deal_type="jeonse")
        assert len(trades) == 1
        assert trades[0].deal_type == "jeonse"
        assert trades[0].amount == 550_000_000  # 55,000 만원 → 550,000,000 원
        assert trades[0].contract_date == datetime.date(2026, 6, 1)


# ---------------------------------------------------------------------------
# Fixture-based test — requires real captured XML from 국토부 API.
# Skipped until serviceKey is obtained and fixture file is captured.
# ---------------------------------------------------------------------------

FIX = Path(__file__).parent / "fixtures" / "molit_sale_11680_202605.xml"


@pytest.mark.skip(reason="needs real captured fixture — pending 국토부 serviceKey")
def test_parse_sale_trades_fixture() -> None:
    xml = FIX.read_text(encoding="utf-8")
    trades = parse_trades(xml, lawd_cd="11680", deal_type="sale")
    assert len(trades) > 0
    t = trades[0]
    assert t.deal_type == "sale"
    assert t.amount > 10_000_000  # 원 단위, 최소 천만원 초과
    assert t.exclusive_area_m2 > 10
    assert isinstance(t.contract_date, datetime.date)
    assert t.apt_name
