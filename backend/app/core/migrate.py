"""Apply db/migrations/*.sql then db/seeds/*.sql once each, tracked in schema_migrations."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def migrate(conn) -> list[str]:
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (filename text PRIMARY KEY, applied_at timestamptz DEFAULT now())")
    done = {r["filename"] for r in conn.execute("SELECT filename FROM schema_migrations")}
    applied = []
    for folder in ("migrations", "seeds"):
        for f in sorted((ROOT / "db" / folder).glob("*.sql")):
            key = f"{folder}/{f.name}"
            if key in done:
                continue
            sql = f.read_text().replace("BEGIN;", "").replace("COMMIT;", "")
            conn.execute(sql)
            conn.execute("INSERT INTO schema_migrations (filename) VALUES (%s)", (key,))
            applied.append(key)
    conn.commit()
    return applied
