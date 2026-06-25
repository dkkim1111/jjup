import datetime
from jjup import ingest
from jjup.clients.naver import NaverComplex, NaverAreaType, NaverListing
from jjup.clients.molit import MolitTrade


def test_upsert_complex_creates_area_types(conn):
    nc = NaverComplex(
        complex_no="C1", name="래미안", lat=37.5, lng=127.05,
        area_types=[NaverAreaType(84.97, 110.0, 33.0)],
    )
    cid = ingest.upsert_complex(conn, nc)
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM area_type WHERE complex_id=%s", (cid,))
        assert cur.fetchone()[0] == 1
    # 재호출 시 중복 생성 안 됨
    cid2 = ingest.upsert_complex(conn, nc)
    assert cid == cid2
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM area_type WHERE complex_id=%s", (cid,))
        assert cur.fetchone()[0] == 1


def test_ingest_molit_matches_existing_complex(conn, monkeypatch):
    nc = NaverComplex(
        complex_no="C1", name="래미안", lat=37.5, lng=127.05,
        area_types=[NaverAreaType(84.97, None, None)],
    )
    ingest.upsert_complex(conn, nc)

    trade = MolitTrade(
        apt_name="래미안", jibun="159", exclusive_area_m2=84.97,
        amount=2_500_000_000, floor=10,
        contract_date=datetime.date(2026, 5, 1),
        legal_dong_code="11680", deal_type="sale",
    )
    monkeypatch.setattr(ingest.molit, "fetch_trades",
                        lambda lawd, ymd, dt: [trade] if dt == "sale" else [])
    monkeypatch.setattr(ingest.kakao, "geocode", lambda addr: (37.50003, 127.05002))

    n = ingest.ingest_molit(conn, "11680", "202605")
    assert n == 1
    with conn.cursor() as cur:
        cur.execute("SELECT amount, deal_type FROM transaction")
        row = cur.fetchone()
    assert row == (2_500_000_000, "sale")
