from __future__ import annotations
import difflib
import psycopg

RADIUS_M = 80
AREA_TOL = 0.5  # 전용면적 허용 오차(㎡)


def match_molit_to_complex(
    conn: psycopg.Connection,
    apt_name: str,
    jibun: str,
    exclusive_area_m2: float,
    candidate_lat: float,
    candidate_lng: float,
) -> tuple[int | None, float, str]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT c.id, c.molit_name,
                   ST_Distance(c.coord::geography,
                               ST_SetSRID(ST_MakePoint(%s,%s),4326)::geography) AS dist,
                   EXISTS (
                     SELECT 1 FROM area_type a
                     WHERE a.complex_id = c.id
                       AND abs(a.exclusive_area_m2 - %s) <= %s
                   ) AS area_match
            FROM complex c
            WHERE c.coord IS NOT NULL
              AND ST_DWithin(c.coord::geography,
                             ST_SetSRID(ST_MakePoint(%s,%s),4326)::geography, %s)
            ORDER BY area_match DESC, dist ASC
            LIMIT 1
            """,
            (
                candidate_lng, candidate_lat,
                exclusive_area_m2, AREA_TOL,
                candidate_lng, candidate_lat, RADIUS_M,
            ),
        )
        row = cur.fetchone()

    if row is None:
        return (None, 0.0, "unmatched")

    cid, molit_name, dist, area_match = row
    # confidence: 거리(0~RADIUS_M) + 면적일치 + 이름유사
    dist_score = max(0.0, 1.0 - (dist / RADIUS_M))  # 0~1
    name_score = difflib.SequenceMatcher(
        None, (apt_name or ""), (molit_name or "")
    ).ratio()
    confidence = 0.5 * dist_score + 0.4 * (1.0 if area_match else 0.0) + 0.1 * name_score

    if area_match and confidence >= 0.8:
        status = "matched"
    elif confidence >= 0.5:
        status = "low_confidence"
    else:
        status = "unmatched"
        return (None, confidence, status)
    return (cid, confidence, status)
