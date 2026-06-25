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


def test_ingest_naver_inserts_complex_and_listing(conn, monkeypatch):
    nc = NaverComplex(
        complex_no="C42", name="자이", lat=37.51, lng=127.06,
        area_types=[NaverAreaType(84.97, None, None)],
    )
    lst = NaverListing(
        listing_no="L1", complex_no="C42", deal_type="sale",
        price=2_200_000_000, exclusive_area_m2=84.97, floor="5",
        direction=None, dong=None, agent=None, posted_at=None,
    )
    monkeypatch.setattr(ingest.naver, "fetch_complexes_by_cortar",
                        lambda cortar: [nc])
    monkeypatch.setattr(ingest.naver, "fetch_listings",
                        lambda complex_no: [lst])

    n = ingest.ingest_naver(conn, "1168000000")
    assert n == 1

    with conn.cursor() as cur:
        cur.execute("SELECT id FROM complex WHERE naver_complex_no=%s", ("C42",))
        crow = cur.fetchone()
        assert crow is not None
        cid = crow[0]

        cur.execute(
            "SELECT price, deal_type, complex_id, area_type_id "
            "FROM listing WHERE naver_listing_no=%s",
            ("L1",),
        )
        lrow = cur.fetchone()
    assert lrow is not None
    price, deal_type, complex_id, area_type_id = lrow
    assert price == 2_200_000_000
    assert deal_type == "sale"
    assert complex_id == cid
    # _area_type_id resolved the listing to the seeded 84.97 area_type
    assert area_type_id is not None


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
    with conn.cursor() as cur:
        cur.execute(
            "SELECT match_status, match_confidence FROM complex WHERE naver_complex_no=%s",
            ("C1",)
        )
        crow = cur.fetchone()
    assert crow[0] in ('matched', 'low_confidence')
    assert crow[1] > 0


def test_upsert_complex_sets_default_match_status(conn):
    nc = NaverComplex(
        complex_no="C99", name="테스트단지", lat=37.5, lng=127.0,
        area_types=[],
    )
    cid = ingest.upsert_complex(conn, nc)
    with conn.cursor() as cur:
        cur.execute(
            "SELECT match_status, match_confidence FROM complex WHERE id=%s", (cid,)
        )
        row = cur.fetchone()
    assert row[0] == 'unmatched'
    assert row[1] == 0


def test_ingest_naver_count_no_inflate_on_rerun(conn, monkeypatch):
    nc = NaverComplex(
        complex_no="C77", name="더샵", lat=37.52, lng=127.07,
        area_types=[],
    )
    monkeypatch.setattr(ingest.naver, "fetch_complexes_by_cortar", lambda cortar: [nc])
    monkeypatch.setattr(ingest.naver, "fetch_listings", lambda complex_no: [])

    n1 = ingest.ingest_naver(conn, "1168000000")
    n2 = ingest.ingest_naver(conn, "1168000000")
    assert n1 == 1
    assert n2 == 0
    # Verify no duplicates
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM complex WHERE naver_complex_no='C77'")
        assert cur.fetchone()[0] == 1
