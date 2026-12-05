"""Integration fixtures: a fresh PostgreSQL database per test session.

Set AV_TEST_PG to a server URL whose user may CREATE DATABASE, e.g.
  AV_TEST_PG="postgresql://postgres@/postgres?host=/var/run/postgresql"
Integration tests are skipped when it is not set.
"""
import os
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(scope="session")
def db_url(tmp_path_factory):
    admin = os.environ.get("AV_TEST_PG")
    if not admin:
        pytest.skip("AV_TEST_PG not set: integration tests need PostgreSQL")
    import psycopg
    name = f"av_test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(admin, autocommit=True) as c:
        c.execute(f"CREATE DATABASE {name}")
    url = admin.replace("/postgres?", f"/{name}?") if "/postgres?" in admin else admin.rsplit("/", 1)[0] + f"/{name}"
    os.environ["AV_DATABASE_URL"] = url
    os.environ["AV_OBJECT_STORE_DIR"] = str(tmp_path_factory.mktemp("objects"))
    from app.core import config, db
    config.get_settings.cache_clear()
    db.reset_pool()
    from app.core.migrate import migrate
    with db.connect() as conn:
        migrate(conn)
    yield url
    db.reset_pool()
    with psycopg.connect(admin, autocommit=True) as c:
        c.execute(f"DROP DATABASE {name} WITH (FORCE)")


@pytest.fixture(scope="session")
def market(db_url):
    """Day 0 on all three demo sources, then day 1 (price cuts, removals, new cars)."""
    from app import pipeline
    day0 = [pipeline.run_source(s) for s in ("demo_a", "demo_b", "demo_c")]
    day1 = [pipeline.run_source(s) for s in ("demo_a", "demo_b", "demo_c")]
    return {"day0": day0, "day1": day1}


@pytest.fixture
def conn(db_url):
    from app.core.db import connect
    with connect() as c:
        yield c
        c.rollback()


@pytest.fixture(scope="session")
def client(market):
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def uid(name: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, name))


def token(sub="user-1", email="camila@example.cl"):
    import jwt
    sub = sub if sub == "not-a-uuid" else uid(sub)
    from app.core.config import get_settings
    return jwt.encode({"sub": sub, "email": email, "aud": "authenticated"}, get_settings().jwt_secret, algorithm="HS256")
