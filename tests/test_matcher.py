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
    """Area matches but distance is moderate and name differs → low_confidence.

    Seeded complex is ~50m from the candidate (within RADIUS_M=80) with a matching
    exclusive area but a non-matching name. With:
      confidence = 0.5*dist_score + 0.4*area_match + 0.1*name_score
    a ~50m distance gives dist_score = 1 - 50/80 ≈ 0.38, area_match = 1.0, and a
    low name_score, landing confidence ≈ 0.61 — inside [0.5, 0.8) → low_confidence.
    Offset 0.00045 deg lat ≈ 50m (1 deg lat ≈ 111km). Observed conf ≈ 0.608.
    """
    cid = _seed_complex(conn, "힐스테이트", 37.5000, 127.0500, 59.99)
    mid, conf, status = matcher.match_molit_to_complex(
        conn, "다른아파트", "200", 59.99, 37.50045, 127.0500
    )
    assert mid == cid
    assert status == "low_confidence"
    assert 0.5 <= conf < 0.8
