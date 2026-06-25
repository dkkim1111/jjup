CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS complex (
    id              BIGSERIAL PRIMARY KEY,
    naver_complex_no TEXT,
    molit_name      TEXT,
    legal_dong_code TEXT NOT NULL,
    jibun_address   TEXT,
    road_address    TEXT,
    coord           geometry(Point, 4326),
    match_confidence DOUBLE PRECISION NOT NULL DEFAULT 0,
    match_status    TEXT NOT NULL DEFAULT 'unmatched'
);
CREATE INDEX IF NOT EXISTS idx_complex_coord ON complex USING GIST (coord);
CREATE UNIQUE INDEX IF NOT EXISTS uq_complex_naver ON complex (naver_complex_no)
    WHERE naver_complex_no IS NOT NULL;

CREATE TABLE IF NOT EXISTS area_type (
    id               BIGSERIAL PRIMARY KEY,
    complex_id       BIGINT NOT NULL REFERENCES complex(id) ON DELETE CASCADE,
    exclusive_area_m2 DOUBLE PRECISION NOT NULL,
    supply_area_m2   DOUBLE PRECISION,
    pyeong           DOUBLE PRECISION,
    UNIQUE (complex_id, exclusive_area_m2)
);

CREATE TABLE IF NOT EXISTS listing (
    id              BIGSERIAL PRIMARY KEY,
    complex_id      BIGINT NOT NULL REFERENCES complex(id) ON DELETE CASCADE,
    area_type_id    BIGINT REFERENCES area_type(id) ON DELETE SET NULL,
    deal_type       TEXT NOT NULL,
    price           BIGINT,
    floor           TEXT,
    direction       TEXT,
    dong            TEXT,
    agent           TEXT,
    naver_listing_no TEXT,
    posted_at       DATE,
    dedup_group     TEXT,
    collected_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_listing_naver ON listing (naver_listing_no)
    WHERE naver_listing_no IS NOT NULL;

CREATE TABLE IF NOT EXISTS transaction (
    id              BIGSERIAL PRIMARY KEY,
    complex_id      BIGINT NOT NULL REFERENCES complex(id) ON DELETE CASCADE,
    area_type_id    BIGINT REFERENCES area_type(id) ON DELETE SET NULL,
    deal_type       TEXT NOT NULL,
    amount          BIGINT NOT NULL,
    floor           INTEGER,
    contract_date   DATE NOT NULL,
    source          TEXT NOT NULL DEFAULT 'molit',
    UNIQUE (complex_id, deal_type, amount, floor, contract_date, area_type_id)
);
