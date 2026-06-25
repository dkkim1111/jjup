from __future__ import annotations
import psycopg
from mcp.server.fastmcp import FastMCP
from jjup import db

mcp = FastMCP("jjup")


def _query_search(conn: psycopg.Connection, query: str) -> list[dict]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT c.id, c.molit_name, c.jibun_address, c.match_status, c.match_confidence,
                   ST_Y(c.coord) AS lat, ST_X(c.coord) AS lng
            FROM complex c
            WHERE c.molit_name ILIKE %s OR c.jibun_address ILIKE %s
            ORDER BY c.molit_name
            LIMIT 50
            """,
            (f"%{query}%", f"%{query}%"),
        )
        cols = [d[0] for d in cur.description]
        rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    for r in rows:
        r["name"] = r.pop("molit_name")
        r["complex_id"] = r.pop("id")
    return rows


def _query_transactions(conn, complex_id: int, area: float | None) -> list[dict]:
    sql = ("SELECT deal_type, amount, floor, contract_date FROM transaction "
           "WHERE complex_id=%s")
    params: list = [complex_id]
    if area is not None:
        sql += (" AND area_type_id IN (SELECT id FROM area_type "
                "WHERE complex_id=%s AND abs(exclusive_area_m2-%s)<=0.5)")
        params += [complex_id, area]
    sql += " ORDER BY contract_date DESC LIMIT 100"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        cols = [d[0] for d in cur.description]
        out = [dict(zip(cols, r)) for r in cur.fetchall()]
    for r in out:
        r["contract_date"] = r["contract_date"].isoformat()
    return out


def _query_listings(conn, complex_id: int, area: float | None) -> list[dict]:
    sql = ("SELECT deal_type, price, floor, direction, dong, agent, posted_at, collected_at "
           "FROM listing WHERE complex_id=%s")
    params: list = [complex_id]
    if area is not None:
        sql += (" AND area_type_id IN (SELECT id FROM area_type "
                "WHERE complex_id=%s AND abs(exclusive_area_m2-%s)<=0.5)")
        params += [complex_id, area]
    sql += " ORDER BY price ASC LIMIT 200"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        cols = [d[0] for d in cur.description]
        out = [dict(zip(cols, r)) for r in cur.fetchall()]
    for r in out:
        if r.get("posted_at"):
            r["posted_at"] = r["posted_at"].isoformat()
        if r.get("collected_at"):
            r["collected_at"] = r["collected_at"].isoformat()
    return out


@mcp.tool()
def search_apartments(query: str) -> list[dict]:
    """단지명 또는 구/동 텍스트로 아파트 단지를 검색한다."""
    conn = db.connect()
    try:
        return _query_search(conn, query)
    finally:
        conn.close()


@mcp.tool()
def get_actual_transactions(complex_id: int, exclusive_area_m2: float | None = None) -> list[dict]:
    """단지(선택적 전용면적)의 매매+전세 실거래 내역을 최신순으로 반환한다."""
    conn = db.connect()
    try:
        return _query_transactions(conn, complex_id, exclusive_area_m2)
    finally:
        conn.close()


@mcp.tool()
def get_listings(complex_id: int, exclusive_area_m2: float | None = None) -> list[dict]:
    """단지(선택적 전용면적)의 매매+전세 현재 매물(호가)을 가격 오름차순으로 반환한다."""
    conn = db.connect()
    try:
        return _query_listings(conn, complex_id, exclusive_area_m2)
    finally:
        conn.close()


def main() -> None:
    mcp.run()
