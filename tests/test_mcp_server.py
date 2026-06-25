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
            "INSERT INTO transaction (complex_id, deal_type, amount, floor, contract_date) "
            "VALUES (%s,'sale',2300000000,10,%s)",
            (cid, datetime.date(2026, 5, 1)),
        )
        cur.execute(
            "INSERT INTO listing (complex_id, deal_type, price, floor) "
            "VALUES (%s,'sale',2200000000,'12')",
            (cid,),
        )
    conn.commit()
    return cid


def test_search_apartments_by_name(conn):
    _seed(conn)
    rows = mcp_server._query_search(conn, "잠실")
    assert any(r["name"] == "잠실엘스" for r in rows)


def test_get_actual_transactions(conn):
    cid = _seed(conn)
    rows = mcp_server._query_transactions(conn, cid, None)
    assert rows[0]["amount"] == 2300000000
    assert rows[0]["deal_type"] == "sale"


def test_get_listings(conn):
    cid = _seed(conn)
    rows = mcp_server._query_listings(conn, cid, None)
    assert rows[0]["price"] == 2200000000
