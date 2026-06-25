import os
import pytest
import psycopg
from jjup import db

TEST_DSN = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://jjup:jjup@localhost:5432/jjup"
)


@pytest.fixture
def conn():
    c = psycopg.connect(TEST_DSN)
    db.apply_schema(c)
    yield c
    # 테스트 격리: 각 테스트 후 데이터 정리
    with c.cursor() as cur:
        cur.execute(
            "TRUNCATE listing, transaction, area_type, complex RESTART IDENTITY CASCADE"
        )
    c.commit()
    c.close()
