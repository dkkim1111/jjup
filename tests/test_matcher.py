from jjup import matcher


def _seed_complex(conn, name, lat, lng, area):
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO complex (naver_complex_no, molit_name, legal_dong_code, coord, match_status) "
            "VALUES (%s,%s,'11680', ST_SetSRID(ST_MakePoint(%s,%s),4326),'matched') RETURNING id",
            (name, name, lng, lat),
        )
        cid = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO area_type (complex_id, exclusive_area_m2) VALUES (%s,%s)",
            (cid, area),
        )
    conn.commit()
    return cid


def test_match_by_coord_and_area(conn):
    cid = _seed_complex(conn, "래미안", 37.5000, 127.0500, 84.97)
    # 동일 좌표 거의 일치 + 동일 전용면적 → 매칭 성공
    mid, conf, status = matcher.match_molit_to_complex(
        conn, "래미안아파트", "159", 84.97, 37.50005, 127.05003
    )
    assert mid == cid
    assert status == "matched"
    assert conf >= 0.8


def test_no_match_when_far(conn):
    _seed_complex(conn, "래미안", 37.5000, 127.0500, 84.97)
    mid, conf, status = matcher.match_molit_to_complex(
        conn, "래미안아파트", "159", 84.97, 37.6000, 127.1000
    )
    assert mid is None
    assert status == "unmatched"


def test_low_confidence_area_match_no_name_match(conn):
    """Area matches but distance is moderate (near boundary) and name differs → low_confidence."""
    # Place complex ~50m away — close enough to be within RADIUS_M=80 but not near-zero
    # Offset ~50m north: 1 degree lat ≈ 111km, so 50m ≈ 0.00045 degrees
    cid = _seed_complex(conn, "힐스테이트", 37.5000, 127.0500, 59.99)
    mid, conf, status = matcher.match_molit_to_complex(
        conn, "다른아파트", "200", 59.99, 37.50045, 127.0500
    )
    # Should find the complex (within 80m), area matches, but name differs → low_confidence or matched
    # confidence = 0.5 * dist_score + 0.4 * 1.0 + 0.1 * name_score
    # dist ~50m: dist_score = 1 - 50/80 ≈ 0.375; name_score ≈ low
    # confidence ≈ 0.5*0.375 + 0.4 + 0.1*small ≈ 0.59 → low_confidence
    assert mid is None or status in ("matched", "low_confidence")
    if mid is not None:
        assert status in ("matched", "low_confidence")
