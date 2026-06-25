import datetime
from jjup import mcp_server, ingest
from jjup.clients.naver import NaverComplex, NaverAreaType


def _seed(conn):
    nc = NaverComplex(
        complex_no="C1", name="잠실엘스", lat=37.5133, lng=127.0855,
        area_types=[NaverAreaType(84.8, None, None)],
    )
    cid = ingest.upsert_complex(conn, nc)
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM area_type WHERE complex_id=%s AND exclusive_area_m2=84.8",
            (cid,),
        )
        atid = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO transaction (complex_id, area_type_id, deal_type, amount, floor, contract_date) "
            "VALUES (%s,%s,'sale',2300000000,10,%s)",
            (cid, atid, datetime.date(2026, 5, 1)),
        )
        cur.execute(
            "INSERT INTO listing (complex_id, area_type_id, deal_type, price, floor) "
            "VALUES (%s,%s,'sale',2200000000,'12')",
            (cid, atid),
        )
    conn.commit()
    return cid


def test_search_apartments_by_name(conn):
    _seed(conn)
    rows = mcp_server._query_search(conn, "잠실")
    match = next((r for r in rows if r["name"] == "잠실엘스"), None)
    assert match is not None
    assert "complex_id" in match


def test_search_apartments_returns_match_confidence(conn):
    _seed(conn)
    rows = mcp_server._query_search(conn, "잠실")
    match = next((r for r in rows if r["name"] == "잠실엘스"), None)
    assert match is not None
    assert "match_confidence" in match


def test_get_actual_transactions(conn):
    cid = _seed(conn)
    rows = mcp_server._query_transactions(conn, cid, None)
    assert rows[0]["amount"] == 2300000000
    assert rows[0]["deal_type"] == "sale"


def test_get_listings(conn):
    cid = _seed(conn)
    rows = mcp_server._query_listings(conn, cid, None)
    assert rows[0]["price"] == 2200000000


def test_get_actual_transactions_area_filter_match(conn):
    cid = _seed(conn)
    rows = mcp_server._query_transactions(conn, cid, 84.8)
    assert len(rows) == 1
    assert rows[0]["amount"] == 2300000000


def test_get_actual_transactions_area_filter_no_match(conn):
    cid = _seed(conn)
    # non-vacuous: unfiltered query returns the row, area filter removes it
    assert mcp_server._query_transactions(conn, cid, None)
    assert mcp_server._query_transactions(conn, cid, 200.0) == []


def test_get_listings_area_filter_match(conn):
    cid = _seed(conn)
    rows = mcp_server._query_listings(conn, cid, 84.8)
    assert len(rows) == 1
    assert rows[0]["price"] == 2200000000


def test_get_listings_area_filter_no_match(conn):
    cid = _seed(conn)
    # non-vacuous: unfiltered query returns the row, area filter removes it
    assert mcp_server._query_listings(conn, cid, None)
    assert mcp_server._query_listings(conn, cid, 200.0) == []
