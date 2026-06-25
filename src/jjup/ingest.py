from __future__ import annotations
import argparse
import psycopg
from jjup import db, matcher
from jjup.clients import naver, molit, kakao


def upsert_complex(conn: psycopg.Connection, nc: naver.NaverComplex) -> int:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO complex (naver_complex_no, molit_name, legal_dong_code, coord)
            -- ST_MakePoint takes (lng, lat) order; coord stored as SRID 4326
            VALUES (%s,%s,'', ST_SetSRID(ST_MakePoint(%s,%s),4326))
            ON CONFLICT (naver_complex_no) WHERE naver_complex_no IS NOT NULL
            DO UPDATE SET coord = EXCLUDED.coord
            RETURNING id
            """,
            (nc.complex_no, nc.name, nc.lng, nc.lat),
        )
        cid = cur.fetchone()[0]
        for a in nc.area_types:
            cur.execute(
                """INSERT INTO area_type (complex_id, exclusive_area_m2, supply_area_m2, pyeong)
                   VALUES (%s,%s,%s,%s)
                   ON CONFLICT (complex_id, exclusive_area_m2) DO NOTHING""",
                (cid, a.exclusive_area_m2, a.supply_area_m2, a.pyeong),
            )
    conn.commit()
    return cid


def _area_type_id(conn, complex_id, area_m2):
    if area_m2 is None:
        return None
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM area_type WHERE complex_id=%s "
            "AND abs(exclusive_area_m2-%s)<=0.5 LIMIT 1",
            (complex_id, area_m2),
        )
        r = cur.fetchone()
    return r[0] if r else None


def ingest_naver(conn: psycopg.Connection, cortar_no: str) -> int:
    complexes = naver.fetch_complexes_by_cortar(cortar_no)
    count = 0
    for nc in complexes:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM complex WHERE naver_complex_no=%s", (nc.complex_no,))
            pre_exists = cur.fetchone() is not None
        cid = upsert_complex(conn, nc)
        listings = naver.fetch_listings(nc.complex_no)
        with conn.cursor() as cur:
            for lst in listings:
                atid = _area_type_id(conn, cid, lst.exclusive_area_m2)
                cur.execute(
                    """INSERT INTO listing
                       (complex_id, area_type_id, deal_type, price, floor, direction,
                        dong, agent, naver_listing_no, posted_at)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                       ON CONFLICT (naver_listing_no) WHERE naver_listing_no IS NOT NULL
                       DO NOTHING""",
                    (cid, atid, lst.deal_type, lst.price, lst.floor, lst.direction,
                     lst.dong, lst.agent, lst.listing_no, lst.posted_at),
                )
        conn.commit()
        if not pre_exists:
            count += 1
    return count


def ingest_molit(conn: psycopg.Connection, lawd_cd: str, deal_ymd: str) -> int:
    inserted = 0
    for deal_type in ("sale", "jeonse"):
        for t in molit.fetch_trades(lawd_cd, deal_ymd, deal_type):
            coord = kakao.geocode(f"서울특별시 {t.jibun} {t.apt_name}") or kakao.geocode(t.apt_name)
            if coord is None:
                continue
            lat, lng = coord
            cid, conf, status = matcher.match_molit_to_complex(
                conn, t.apt_name, t.jibun, t.exclusive_area_m2, lat, lng
            )
            if cid is None:
                continue
            atid = _area_type_id(conn, cid, t.exclusive_area_m2)
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO transaction
                       (complex_id, area_type_id, deal_type, amount, floor, contract_date, source)
                       VALUES (%s,%s,%s,%s,%s,%s,'molit')
                       ON CONFLICT DO NOTHING""",
                    (cid, atid, t.deal_type, t.amount, t.floor, t.contract_date),
                )
                if cur.rowcount > 0:
                    inserted += 1
                cur.execute(
                    "UPDATE complex SET match_confidence=%s, match_status=%s "
                    "WHERE id=%s AND %s > match_confidence",
                    (conf, status, cid, conf),
                )
            conn.commit()
    return inserted


def main() -> None:
    ap = argparse.ArgumentParser(description="jjup 적재 CLI")
    ap.add_argument("--cortar", required=True, help="네이버 cortarNo")
    ap.add_argument("--lawd", required=True, help="법정동코드 5자리")
    ap.add_argument("--ymd", required=True, help="실거래 조회 YYYYMM")
    args = ap.parse_args()
    conn = db.connect()
    db.apply_schema(conn)
    n_complex = ingest_naver(conn, args.cortar)
    n_trade = ingest_molit(conn, args.lawd, args.ymd)
    print(f"적재 완료: 단지 {n_complex}개, 실거래 {n_trade}건")
    conn.close()
