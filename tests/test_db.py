def test_apply_schema_creates_tables(conn):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema='public' ORDER BY table_name"
        )
        tables = {r[0] for r in cur.fetchall()}
    assert {"complex", "area_type", "listing", "transaction"} <= tables


def test_postgis_distance_in_meters(conn):
    # 강남역(127.0276,37.4979) ~ 역삼역(127.0364,37.5006) 약 800~900m
    with conn.cursor() as cur:
        cur.execute(
            "SELECT ST_Distance("
            "ST_SetSRID(ST_MakePoint(127.0276,37.4979),4326)::geography,"
            "ST_SetSRID(ST_MakePoint(127.0364,37.5006),4326)::geography)"
        )
        dist = cur.fetchone()[0]
    assert 600 < dist < 1200
